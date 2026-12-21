<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import type { SubmitFunction } from '@sveltejs/kit';
	import { untrack } from 'svelte';
	import type { Category } from '$lib/api/categories';
	import {
		emptyAdFormValues,
		validateImageFiles,
		type AdFormResult,
		type AdFormValues,
		type AdImageView
	} from './form';
	import Button from '$lib/ui/forms/Button.svelte';
	import FieldMessage from '$lib/ui/forms/FieldMessage.svelte';
	import FileField from '$lib/ui/forms/FileField.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import SelectField from '$lib/ui/forms/SelectField.svelte';
	import Textarea from '$lib/ui/forms/Textarea.svelte';
	import ImageGallery from '$lib/ui/media/ImageGallery.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';

	type EditableImage = AdImageView & { remove: boolean };

	let {
		categories,
		initialValues = emptyAdFormValues,
		images = [],
		result,
		adId,
		submitLabel = 'Сохранить объявление'
	}: {
		categories: readonly Category[];
		initialValues?: AdFormValues;
		images?: readonly AdImageView[];
		result?: AdFormResult;
		adId?: number;
		submitLabel?: string;
	} = $props();

	const values = $derived(result?.values ?? initialValues);
	const errors = $derived(result?.errors ?? {});
	const actualAdId = $derived(result?.adId ?? adId);
	const options = $derived(
		categories.map((category) => ({ value: String(category.id), label: category.name }))
	);
	let files = $state<FileList | undefined>();
	let existingImages = $state<EditableImage[]>(
		untrack(() => images.map((image) => ({ ...image, remove: false })))
	);
	let newImages = $state<Array<{ src: string; name: string }>>([]);
	let activeImageIndex = $state(0);
	let submitting = $state(false);

	const selectedFiles = $derived(files ? Array.from(files) : []);
	const retainedCount = $derived(existingImages.filter((image) => !image.remove).length);
	const mainImageId = $derived(existingImages.find((image) => !image.remove)?.id);
	const clientImageError = $derived(validateImageFiles(selectedFiles, retainedCount));
	const imageError = $derived(clientImageError ?? errors.images);
	const galleryImages = $derived([
		...existingImages
			.filter((image) => !image.remove)
			.map((image) => ({ id: image.id, src: image.src, alt: image.name })),
		...newImages.map((image, index) => ({
			id: `new-${index}`,
			src: image.src,
			alt: image.name
		}))
	]);

	$effect(() => {
		const nextImages = images;
		existingImages = nextImages.map((image) => ({ ...image, remove: false }));
	});

	$effect(() => {
		const previews = selectedFiles.map((file) => ({
			src: URL.createObjectURL(file),
			name: file.name
		}));
		newImages = previews;
		return () => {
			for (const preview of previews) URL.revokeObjectURL(preview.src);
		};
	});

	function selectNewCover() {
		const ordered = [...selectedFiles];
		const [cover] = ordered.splice(activeImageIndex, 1);
		if (!cover) return;
		const transfer = new DataTransfer();
		transfer.items.add(cover);
		for (const file of ordered) transfer.items.add(file);
		files = transfer.files;
		activeImageIndex = 0;
	}

	function moveImage(index: number, destination: number) {
		if (destination < 0 || destination >= existingImages.length) return;
		const reordered = [...existingImages];
		const [image] = reordered.splice(index, 1);
		reordered.splice(destination, 0, image);
		existingImages = reordered;
	}

	const submit: SubmitFunction = ({ cancel }) => {
		if (submitting || clientImageError) return cancel();
		submitting = true;
		return async ({ update }) => {
			try {
				await update({ reset: false });
			} finally {
				submitting = false;
			}
		};
	};
</script>

<form
	class="ad-form"
	method="post"
	action="?/save"
	enctype="multipart/form-data"
	use:enhance={submit}
>
	{#if actualAdId}
		<input type="hidden" name="ad_id" value={actualAdId} />
	{/if}
	<input
		type="hidden"
		name="original_image_ids"
		value={JSON.stringify(images.map((image) => image.id))}
	/>
	<input
		type="hidden"
		name="image_order"
		value={JSON.stringify(existingImages.map((image) => image.id))}
	/>

	{#if result?.message}
		<StatusNotice variant={result.partial ? 'warning' : 'error'} message={result.message} />
		{#if result.conflict && actualAdId}
			<a data-sveltekit-reload href={resolve('/ads/[id]/edit', { id: String(actualAdId) })}
				>Загрузить актуальную версию объявления</a
			>
		{/if}
	{/if}

	<section class="ad-form__fields" aria-labelledby="ad-info">
		<h2 id="ad-info">Об объявлении</h2>
		<FormField id="ad-title" label="Заголовок">
			<input
				class="field-control"
				id="ad-title"
				name="title"
				placeholder="Переноска для кошки"
				value={values.title}
				maxlength="256"
				required
				disabled={submitting}
				aria-invalid={errors.title ? 'true' : undefined}
				aria-describedby={errors.title ? 'ad-title-error' : undefined}
			/>
			{#if errors.title}<FieldMessage
					id="ad-title-error"
					variant="error"
					message={errors.title}
				/>{/if}
		</FormField>

		<FormField id="ad-description" label="Описание">
			<Textarea
				id="ad-description"
				name="description"
				value={values.description}
				rows={7}
				required
				disabled={submitting}
				invalid={Boolean(errors.description)}
				aria-describedby={errors.description ? 'ad-description-error' : undefined}
			/>
			{#if errors.description}
				<FieldMessage id="ad-description-error" variant="error" message={errors.description} />
			{/if}
		</FormField>

		<FormField
			id="ad-contacts"
			label="Публичные контакты"
			hint="Эти контакты увидят все посетители объявления."
		>
			{#snippet children(hintId)}
				<Textarea
					id="ad-contacts"
					name="contacts"
					value={values.contacts}
					rows={3}
					placeholder="Телефон, email или другой способ связи"
					required
					disabled={submitting}
					invalid={Boolean(errors.contacts)}
					aria-describedby={[hintId, errors.contacts ? 'ad-contacts-error' : undefined]
						.filter(Boolean)
						.join(' ') || undefined}
				/>
				{#if errors.contacts}
					<FieldMessage id="ad-contacts-error" variant="error" message={errors.contacts} />
				{/if}
			{/snippet}
		</FormField>

		<div class="ad-form__row">
			<FormField id="ad-price" label="Цена, ₽">
				<input
					class="field-control"
					id="ad-price"
					name="price"
					type="number"
					inputmode="decimal"
					min="0"
					step="0.01"
					value={values.price}
					placeholder="0.00"
					required
					disabled={submitting}
					aria-invalid={errors.price ? 'true' : undefined}
					aria-describedby={errors.price ? 'ad-price-error' : undefined}
				/>
				{#if errors.price}<FieldMessage
						id="ad-price-error"
						variant="error"
						message={errors.price}
					/>{/if}
			</FormField>

			<FormField id="ad-category" label="Категория">
				<SelectField
					id="ad-category"
					name="category_id"
					value={values.category_id}
					{options}
					placeholder="Выберите категорию"
					required
					disabled={submitting}
					invalid={Boolean(errors.category_id)}
					aria-describedby={errors.category_id ? 'ad-category-error' : undefined}
				/>
				{#if errors.category_id}
					<FieldMessage id="ad-category-error" variant="error" message={errors.category_id} />
				{/if}
			</FormField>
		</div>
	</section>

	<section class="ad-form__media" aria-labelledby="ad-images-heading">
		<div class="ad-form__media-heading">
			<h2 id="ad-images-heading">Изображения</h2>
			<p id="ad-images-order-hint">
				Первое изображение станет основным. Всего можно добавить до 10 изображений.
			</p>
		</div>

		<FormField id="ad-images" label="Добавить изображения">
			<FileField
				id="ad-images"
				name="images"
				bind:files
				disabled={submitting}
				aria-describedby={['ad-images-order-hint', imageError ? 'ad-images-error' : undefined]
					.filter(Boolean)
					.join(' ')}
			/>
			{#if imageError}<FieldMessage
					id="ad-images-error"
					variant="error"
					message={imageError}
				/>{/if}
		</FormField>
		{#if galleryImages.length}
			<ImageGallery
				images={galleryImages}
				bind:activeIndex={activeImageIndex}
				label="Предпросмотр изображений объявления"
			/>
			{#if !retainedCount && activeImageIndex > 0}
				<Button variant="secondary" onclick={selectNewCover} disabled={submitting}
					>Сделать основным</Button
				>
			{:else if activeImageIndex === 0}
				<strong>Обложка объявления</strong>
			{/if}
		{/if}

		{#if existingImages.length > 0}
			<ul class="ad-form__image-list" aria-label="Загруженные изображения">
				{#each existingImages as image, index (image.id)}
					<li class:ad-form__image--removed={image.remove}>
						<span class="ad-form__image-name"
							><img src={image.src} alt="" width="52" height="52" />
							{#if image.id === mainImageId}<strong>Основное:</strong>{/if}
							{image.name}
						</span>
						<div class="ad-form__image-actions">
							{#if index > 0 && !image.remove}
								<Button
									variant="secondary"
									disabled={submitting}
									onclick={() => moveImage(index, 0)}
								>
									Сделать основным
								</Button>
							{/if}
							<Button
								variant="secondary"
								disabled={submitting || image.remove || index === 0}
								onclick={() => moveImage(index, index - 1)}
								aria-label={`Переместить ${image.name} раньше`}
							>
								←
							</Button>
							<Button
								variant="secondary"
								disabled={submitting || image.remove || index === existingImages.length - 1}
								onclick={() => moveImage(index, index + 1)}
								aria-label={`Переместить ${image.name} позже`}
							>
								→
							</Button>
							<label class="ad-form__remove-image">
								<input
									type="checkbox"
									name="delete_image"
									value={image.id}
									bind:checked={image.remove}
								/>
								Удалить
							</label>
						</div>
					</li>
				{/each}
			</ul>
		{/if}
	</section>

	<div class="ad-form__actions">
		<Button type="submit" disabled={submitting || Boolean(clientImageError)}>
			{submitting ? 'Сохраняем…' : submitLabel}
		</Button>
		<a class="ad-form__cancel" href={resolve('/my/ads')}>Отмена</a>
	</div>
</form>

<style>
	.ad-form {
		display: grid;
		gap: 1.5rem;
		grid-template-columns: minmax(0, 1fr);
	}

	.ad-form__fields,
	.ad-form__media {
		display: grid;
		gap: 1.1rem;
		grid-template-columns: minmax(0, 1fr);
		padding: clamp(1rem, 3vw, 2rem);
		border: 1px solid var(--border);
		background: white;
		border-radius: 20px;
	}

	.ad-form__row {
		display: grid;
		gap: 1rem;
	}

	h2 {
		font-family: var(--display);
		margin: 0;
		font-size: 1.15rem;
	}

	.ad-form__media-heading p {
		margin: 0.35rem 0 0;
		color: var(--text-muted);
		font-size: 0.9rem;
	}

	.ad-form__image-list {
		display: grid;
		gap: 0.65rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.ad-form__image-list > li {
		display: grid;
		gap: 0.65rem;
		padding: 0.75rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
	}

	.ad-form__image--removed {
		opacity: 0.65;
	}

	.ad-form__image--removed .ad-form__image-name {
		text-decoration: line-through;
	}

	.ad-form__image-name img {
		width: 52px;
		height: 52px;
		object-fit: cover;
		border-radius: 10px;
	}
	.ad-form__image-name {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
		min-width: 0;
		overflow-wrap: anywhere;
		font-size: 0.9rem;
	}

	.ad-form__image-actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.45rem;
	}

	.ad-form__image-actions :global(.button) {
		min-height: 44px;
		padding: 0.55rem 0.7rem;
		font-size: 0.82rem;
	}

	.ad-form__remove-image {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		min-height: 44px;
		font-size: 0.875rem;
		cursor: pointer;
	}

	.ad-form__actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.75rem;
		padding-top: 0.5rem;
	}

	.ad-form__cancel {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		padding: 0.75rem 1rem;
		color: var(--text-muted);
		font-weight: 600;
	}

	@media (min-width: 640px) {
		.ad-form__row {
			grid-template-columns: 1fr 1fr;
		}
	}
</style>
