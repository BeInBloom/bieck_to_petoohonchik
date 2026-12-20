<script lang="ts">
	import type { Snippet } from 'svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';

	let {
		eyebrow,
		title,
		description,
		children,
		footer
	}: {
		eyebrow: string;
		title: string;
		description: string;
		children?: Snippet;
		footer?: Snippet;
	} = $props();
</script>

<PageContainer narrow={true}>
	<section class="auth-page">
		<div class="auth-panel">
			<header class="auth-panel__header">
				<p class="auth-panel__eyebrow">{eyebrow}</p>
				<h1 class="auth-panel__title">{title}</h1>
				<p class="auth-panel__description">{description}</p>
			</header>

			{#if children}
				{@render children()}
			{/if}

			{#if footer}
				<footer class="auth-panel__footer">{@render footer()}</footer>
			{/if}
		</div>
	</section>
</PageContainer>

<style>
	.auth-page {
		padding: 2rem 0 4rem;
	}

	.auth-panel {
		display: grid;
		gap: 1.5rem;
		padding: 1.5rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.auth-panel__header {
		display: grid;
		gap: 0.5rem;
	}

	.auth-panel__eyebrow,
	.auth-panel__title,
	.auth-panel__description,
	.auth-panel__footer :global(p) {
		margin: 0;
	}

	.auth-panel__eyebrow {
		font-size: 0.875rem;
		font-weight: 600;
		color: var(--primary);
	}

	.auth-panel__title {
		font-size: clamp(1.75rem, 4vw, 2.25rem);
		line-height: 1.1;
	}

	.auth-panel__description,
	.auth-panel__footer {
		color: var(--text-muted);
		line-height: 1.5;
	}

	.auth-panel__footer {
		display: grid;
		gap: 0.65rem;
		padding-top: 0.25rem;
		font-size: 0.925rem;
	}

	.auth-panel__footer :global(a) {
		color: var(--primary);
		font-weight: 600;
		text-decoration: underline;
		text-underline-offset: 0.2em;
	}

	@media (min-width: 640px) {
		.auth-page {
			padding-top: 3rem;
		}

		.auth-panel {
			padding: 2rem;
		}
	}
</style>
