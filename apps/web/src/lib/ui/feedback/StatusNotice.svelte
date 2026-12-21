<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		variant?: 'info' | 'success' | 'warning' | 'error';
		title?: string;
		message?: string;
		children?: Snippet;
	};

	let { variant = 'info', title, message, children }: Props = $props();
</script>

<div
	class={`status-notice status-notice--${variant}`}
	role={variant === 'error' ? 'alert' : 'status'}
	aria-live={variant === 'error' ? 'assertive' : 'polite'}
>
	{#if variant === 'success'}
		<svg class="status-notice__icon" viewBox="0 0 24 24" aria-hidden="true"
			><path d="M12 2l3 3h4v4l3 3-3 3v4h-4l-3 3-3-3H5v-4l-3-3 3-3V5h4Z" fill="var(--lime)" /><path
				d="m8 12 3 3 5-6"
			/></svg
		>
	{:else}
		<svg class="status-notice__icon" viewBox="0 0 24 24" aria-hidden="true">
			<circle cx="12" cy="12" r="9"></circle>
			<path d="M12 11v6"></path>
			<path d="M12 7h.01"></path>
		</svg>
	{/if}
	<div class="status-notice__content">
		{#if title}
			<strong class="status-notice__title">{title}</strong>
		{/if}
		{#if children}
			<div class="status-notice__body">{@render children()}</div>
		{:else if message}
			<p class="status-notice__message">{message}</p>
		{/if}
	</div>
</div>

<style>
	.status-notice {
		display: flex;
		align-items: flex-start;
		gap: 0.75rem;
		padding: 0.875rem 1rem;
		border: 1px solid var(--notice-border);
		border-radius: var(--radius);
		background: var(--notice-bg);
		color: var(--notice-text);
	}

	.status-notice--info {
		--notice-border: var(--lavender);
		--notice-bg: var(--surface-muted);
		--notice-text: var(--primary-hover);
	}

	.status-notice--success {
		--notice-border: var(--lime);
		--notice-bg: #f3ffe4;
		--notice-text: #176247;
	}

	.status-notice--warning {
		--notice-border: #ead39a;
		--notice-bg: #fff9e9;
		--notice-text: #785510;
	}

	.status-notice--error {
		--notice-border: #ecc1bd;
		--notice-bg: #fff4f2;
		--notice-text: var(--danger);
	}

	.status-notice__icon {
		width: 1.25rem;
		height: 1.25rem;
		flex: 0 0 auto;
		margin-top: 0.1rem;
		fill: none;
		stroke: currentColor;
		stroke-linecap: round;
		stroke-width: 1.8;
	}

	.status-notice__content {
		min-width: 0;
	}

	.status-notice__title {
		display: block;
		margin-bottom: 0.2rem;
		line-height: 1.4;
	}

	.status-notice__message,
	.status-notice__body {
		margin: 0;
		font-size: 0.925rem;
		line-height: 1.5;
		overflow-wrap: anywhere;
	}

	.status-notice__body > :global(:first-child) {
		margin-top: 0;
	}

	.status-notice__body > :global(:last-child) {
		margin-bottom: 0;
	}
</style>
