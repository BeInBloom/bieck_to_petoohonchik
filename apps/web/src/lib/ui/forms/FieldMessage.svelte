<script lang="ts">
	import type { Snippet } from 'svelte';

	type Props = {
		id?: string;
		variant?: 'hint' | 'error' | 'success';
		message?: string;
		children?: Snippet;
	};

	let { id, variant = 'hint', message, children }: Props = $props();
</script>

<p
	{id}
	class={`field-message field-message--${variant}`}
	role={variant === 'error' ? 'alert' : undefined}
	aria-live={variant === 'error' ? 'assertive' : 'polite'}
>
	{#if children}
		{@render children()}
	{:else}
		{message}
	{/if}
</p>

<style>
	.field-message {
		margin: 0;
		font-size: 0.875rem;
		line-height: 1.45;
	}

	.field-message--hint {
		color: var(--text-muted);
	}

	.field-message--error {
		color: var(--danger);
	}

	.field-message--success {
		color: var(--success);
	}
</style>
