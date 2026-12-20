<script lang="ts">
	export type GalleryImage = {
		id?: string | number;
		src: string;
		alt?: string;
		width?: number;
		height?: number;
	};

	type Props = {
		images: ReadonlyArray<GalleryImage>;
		activeIndex?: number;
		label?: string;
		placeholderLabel?: string;
	};

	let {
		images,
		activeIndex = $bindable(0),
		label = 'Галерея изображений',
		placeholderLabel = 'Изображения пока не добавлены'
	}: Props = $props();

	const safeActiveIndex = $derived(
		images.length === 0 ? 0 : Math.max(0, Math.min(activeIndex, images.length - 1))
	);
	const activeImage = $derived(images[safeActiveIndex]);

	$effect(() => {
		if (activeIndex !== safeActiveIndex) activeIndex = safeActiveIndex;
	});

	function selectImage(index: number) {
		activeIndex = index;
	}

	function showPrevious() {
		if (images.length < 2) return;
		activeIndex = (safeActiveIndex - 1 + images.length) % images.length;
	}

	function showNext() {
		if (images.length < 2) return;
		activeIndex = (safeActiveIndex + 1) % images.length;
	}

	function handleKeydown(event: KeyboardEvent) {
		if (images.length < 2) return;
		if (event.key === 'ArrowLeft') {
			event.preventDefault();
			showPrevious();
		} else if (event.key === 'ArrowRight') {
			event.preventDefault();
			showNext();
		} else if (event.key === 'Home') {
			event.preventDefault();
			selectImage(0);
		} else if (event.key === 'End') {
			event.preventDefault();
			selectImage(images.length - 1);
		}
	}
</script>

<section class="image-gallery" aria-label={label} aria-roledescription="carousel">
	{#if activeImage}
		<div
			class="image-gallery__viewport"
			role="group"
			aria-roledescription="slide"
			aria-label={`${safeActiveIndex + 1} из ${images.length}`}
			aria-live="polite"
			aria-atomic="true"
		>
			<img
				class="image-gallery__image"
				src={activeImage.src}
				alt={activeImage.alt ?? `Изображение ${safeActiveIndex + 1}`}
				width={activeImage.width}
				height={activeImage.height}
				decoding="async"
			/>

			{#if images.length > 1}
				<button
					class="image-gallery__control image-gallery__control--previous"
					type="button"
					aria-label="Предыдущее изображение"
					onclick={showPrevious}
					onkeydown={handleKeydown}
				>
					<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 18-6-6 6-6"></path></svg>
				</button>
				<button
					class="image-gallery__control image-gallery__control--next"
					type="button"
					aria-label="Следующее изображение"
					onclick={showNext}
					onkeydown={handleKeydown}
				>
					<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"></path></svg>
				</button>
				<span class="image-gallery__counter" aria-hidden="true">
					{safeActiveIndex + 1} / {images.length}
				</span>
			{/if}
		</div>

		{#if images.length > 1}
			<div class="image-gallery__thumbnails" role="group" aria-label="Выбор изображения">
				{#each images as image, index (image.id ?? image.src)}
					<button
						class="image-gallery__thumbnail"
						class:image-gallery__thumbnail--active={index === safeActiveIndex}
						type="button"
						aria-label={`Показать изображение ${index + 1}`}
						aria-current={index === safeActiveIndex ? 'true' : undefined}
						onclick={() => selectImage(index)}
						onkeydown={handleKeydown}
					>
						<img src={image.src} alt="" loading="lazy" decoding="async" />
					</button>
				{/each}
			</div>
		{/if}
	{:else}
		<div class="image-gallery__placeholder" role="img" aria-label={placeholderLabel}>
			<svg viewBox="0 0 48 48" aria-hidden="true">
				<rect x="7" y="9" width="34" height="30" rx="3"></rect>
				<circle cx="18" cy="19" r="3"></circle>
				<path d="m11 35 9-10 6 6 5-5 7 9"></path>
			</svg>
			<span>{placeholderLabel}</span>
		</div>
	{/if}
</section>

<style>
	.image-gallery {
		display: grid;
		gap: 0.75rem;
		min-width: 0;
	}

	.image-gallery__viewport,
	.image-gallery__placeholder {
		position: relative;
		overflow: hidden;
		width: 100%;
		aspect-ratio: 4 / 3;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface-muted);
	}

	.image-gallery__viewport:focus-visible {
		outline: 3px solid color-mix(in srgb, var(--primary) 35%, transparent);
		outline-offset: 2px;
	}

	.image-gallery__image {
		display: block;
		width: 100%;
		height: 100%;
		object-fit: contain;
	}

	.image-gallery__control {
		position: absolute;
		top: 50%;
		display: grid;
		place-items: center;
		width: 2.75rem;
		height: 2.75rem;
		padding: 0;
		border: 1px solid rgb(255 255 255 / 0.55);
		border-radius: 50%;
		background: rgb(24 33 49 / 0.72);
		color: #fff;
		cursor: pointer;
		transform: translateY(-50%);
	}

	.image-gallery__control:hover {
		background: rgb(24 33 49 / 0.9);
	}

	.image-gallery__control--previous {
		left: 0.75rem;
	}

	.image-gallery__control--next {
		right: 0.75rem;
	}

	.image-gallery__control svg {
		width: 1.4rem;
		height: 1.4rem;
		fill: none;
		stroke: currentColor;
		stroke-linecap: round;
		stroke-linejoin: round;
		stroke-width: 2;
	}

	.image-gallery__counter {
		position: absolute;
		right: 0.75rem;
		bottom: 0.75rem;
		padding: 0.25rem 0.55rem;
		border-radius: 999px;
		background: rgb(24 33 49 / 0.72);
		color: #fff;
		font-size: 0.75rem;
		font-variant-numeric: tabular-nums;
	}

	.image-gallery__thumbnails {
		display: grid;
		grid-auto-columns: 4.5rem;
		grid-auto-flow: column;
		gap: 0.5rem;
		overflow-x: auto;
		padding: 0.15rem 0.15rem 0.35rem;
		scroll-snap-type: x proximity;
	}

	.image-gallery__thumbnail {
		overflow: hidden;
		width: 4.5rem;
		height: 4.5rem;
		padding: 0;
		border: 2px solid transparent;
		border-radius: calc(var(--radius) - 2px);
		background: var(--surface-muted);
		cursor: pointer;
		scroll-snap-align: start;
	}

	.image-gallery__thumbnail--active {
		border-color: var(--primary);
	}

	.image-gallery__thumbnail img {
		display: block;
		width: 100%;
		height: 100%;
		object-fit: cover;
	}

	.image-gallery__placeholder {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.75rem;
		padding: 1rem;
		color: var(--text-muted);
		text-align: center;
	}

	.image-gallery__placeholder svg {
		width: 3.5rem;
		height: 3.5rem;
		fill: none;
		stroke: currentColor;
		stroke-linecap: round;
		stroke-linejoin: round;
		stroke-width: 1.4;
	}

	@media (max-width: 479px) {
		.image-gallery__control {
			width: 2.5rem;
			height: 2.5rem;
		}
	}

	@media (prefers-reduced-motion: no-preference) {
		.image-gallery__thumbnail,
		.image-gallery__control {
			transition:
				background-color 120ms ease,
				border-color 120ms ease;
		}
	}
</style>
