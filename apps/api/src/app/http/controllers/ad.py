from typing import Annotated

from litestar import Controller, Response, delete, get, patch, post, put
from litestar.datastructures import UploadFile
from litestar.enums import RequestEncodingType
from litestar.exceptions import NotFoundException
from litestar.params import Body, Dependency, Parameter
from litestar.status_codes import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
)

from app.domain import Actor
from app.http.ad_upload_limit import MAX_AD_REQUEST_BODY_SIZE
from app.http.schemas import AdRead, AdsPageRead
from app.http.schemas.ad import MAX_INT64, AdCreate, AdCreated, AdEditForm, AdImageOrder, AdUpdate
from app.services.ad_exceptions import InvalidAdImageError
from app.services.ad_image_validation import MAX_AD_IMAGE_SIZE_BYTES, MAX_AD_IMAGES
from app.services.ad_service import AdServiceContract
from app.services.models import AdImageUpload


class AdsController(Controller):
    path = "/ads"
    request_max_body_size = MAX_AD_REQUEST_BODY_SIZE

    @get(status_code=HTTP_200_OK)
    async def list_ads(
        self,
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        current_actor: Annotated[Actor | None, Dependency(skip_validation=True)],
        limit: Annotated[int, Parameter(ge=1, le=100)] = 20,
        offset: Annotated[
            int, Parameter(ge=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})
        ] = 0,
        search: Annotated[str | None, Parameter(min_length=1, max_length=256)] = None,
        category_id: Annotated[
            int | None,
            Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64}),
        ] = None,
    ) -> AdsPageRead:
        page = await ad_service.list_ads(
            limit,
            offset,
            viewer=current_actor,
            search=search,
            category_id=category_id,
        )

        return AdsPageRead(
            items=AdRead.validate_list(page.items),
            limit=page.limit,
            offset=page.offset,
            total=page.total,
        )

    @get("/mine", status_code=HTTP_200_OK)
    async def list_own_ads(
        self,
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
        limit: Annotated[int, Parameter(ge=1, le=100)] = 20,
        offset: Annotated[
            int, Parameter(ge=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})
        ] = 0,
    ) -> AdsPageRead:
        page = await ad_service.list_own_ads(limit, offset, required_actor)
        return AdsPageRead(
            items=AdRead.validate_list(page.items),
            limit=page.limit,
            offset=page.offset,
            total=page.total,
        )

    @get("/{id:int}", status_code=HTTP_200_OK)
    async def get_ad(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        current_actor: Annotated[Actor | None, Dependency(skip_validation=True)],
    ) -> AdRead:
        ad = await ad_service.get_ad(id, current_actor)
        if ad is None:
            raise NotFoundException("ad not found")
        return AdRead.validate_value(ad)

    @post(status_code=HTTP_201_CREATED)
    async def post_ad(
        self,
        data: AdCreate,
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdCreated:
        id = await ad_service.create_ad(data.to_command(), actor=required_actor)
        return AdCreated(status="ok", id=id)

    @put("/{id:int}", status_code=HTTP_200_OK)
    async def put_ad(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: Annotated[AdEditForm, Body(media_type=RequestEncodingType.MULTI_PART)],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdRead:
        payload = data.payload
        changes = payload.to_changes()
        gallery = payload.to_gallery()
        uploads = await _read_uploads(data.images)
        ad = await ad_service.edit_ad(id, required_actor, changes, gallery, uploads)
        return AdRead.validate_value(ad)

    @patch("/{id:int}", status_code=HTTP_200_OK)
    async def patch_ad(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: AdUpdate,
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdRead:
        ad = await ad_service.update_ad(id, required_actor, data.to_changes())
        return AdRead.validate_value(ad)

    @delete("/{id:int}", status_code=HTTP_204_NO_CONTENT)
    async def delete_ad(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> None:
        await ad_service.delete_ad(id, required_actor)

    @post("/{id:int}/hide", status_code=HTTP_200_OK)
    async def hide_ad(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdRead:
        return await self._set_ad_hidden(id, required_actor, ad_service, hidden=True)

    @post("/{id:int}/unhide", status_code=HTTP_200_OK)
    async def unhide_ad(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdRead:
        return await self._set_ad_hidden(id, required_actor, ad_service, hidden=False)

    async def _set_ad_hidden(
        self,
        id: int,
        actor: Actor,
        ad_service: AdServiceContract,
        *,
        hidden: bool,
    ) -> AdRead:
        ad = await ad_service.set_ad_hidden(id, actor, hidden)
        return AdRead.validate_value(ad)

    @post("/{id:int}/images", status_code=HTTP_200_OK)
    async def post_images(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: Annotated[list[UploadFile], Body(media_type=RequestEncodingType.MULTI_PART)],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdRead:
        uploads = await _read_uploads(data)
        ad = await ad_service.add_images(id, required_actor, uploads)
        return AdRead.validate_value(ad)

    @put("/{id:int}/images", status_code=HTTP_200_OK)
    async def put_images(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: Annotated[list[UploadFile], Body(media_type=RequestEncodingType.MULTI_PART)],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdRead:
        uploads = await _read_uploads(data)
        ad = await ad_service.replace_images(id, required_actor, uploads)
        return AdRead.validate_value(ad)

    @put("/{id:int}/images/order", status_code=HTTP_200_OK)
    async def put_image_order(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: AdImageOrder,
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> AdRead:
        ad = await ad_service.reorder_images(id, required_actor, data.image_ids)
        return AdRead.validate_value(ad)

    @delete("/{id:int}/images/{image_id:int}", status_code=HTTP_204_NO_CONTENT)
    async def delete_image(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        image_id: Annotated[
            int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})
        ],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> None:
        await ad_service.delete_image(id, image_id, required_actor)

    @get("/{id:int}/images/{image_id:int}/content", status_code=HTTP_200_OK)
    async def get_image_content(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        image_id: Annotated[
            int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})
        ],
        ad_service: Annotated[AdServiceContract, Dependency(skip_validation=True)],
        current_actor: Annotated[Actor | None, Dependency(skip_validation=True)],
    ) -> Response[bytes]:
        image = await ad_service.get_image_content(id, image_id, current_actor)
        if image is None:
            raise NotFoundException("image not found")
        return Response(content=image.content, media_type=image.content_type)


async def _read_uploads(files: list[UploadFile]) -> list[AdImageUpload]:
    if len(files) > MAX_AD_IMAGES:
        raise InvalidAdImageError(f"an ad can have at most {MAX_AD_IMAGES} images")
    return [
        AdImageUpload(
            filename=file.filename or "image",
            content_type=file.content_type or "",
            content=await file.read(MAX_AD_IMAGE_SIZE_BYTES + 1),
        )
        for file in files
    ]
