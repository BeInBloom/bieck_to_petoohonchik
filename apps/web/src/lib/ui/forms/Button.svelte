<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { HTMLButtonAttributes } from 'svelte/elements';

	type ButtonVariant = 'primary' | 'secondary' | 'danger';

	type Props = Omit<HTMLButtonAttributes, 'type' | 'children'> & {
		type?: 'button' | 'submit';
		variant?: ButtonVariant;
		children: Snippet;
	};

	let {
		type = 'button',
		variant = 'primary',
		disabled = false,
		class: className = '',
		children,
		...rest
	}: Props = $props();
</script>

<button {...rest} class={`button button--${variant} ${className}`} {type} {disabled}>
	{@render children()}
</button>

<style>
	.button {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-height: 44px;
		padding: 0.75rem 1rem;
		border: 1px solid transparent;
		border-radius: var(--radius);
		font: inherit;
		font-size: 0.95rem;
		font-weight: 750;
		line-height: 1.25;
		overflow-wrap: anywhere;
		cursor: pointer;
		transition:
			background-color 120ms ease,
			border-color 120ms ease,
			color 120ms ease,
			opacity 120ms ease;
	}

	.button:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.button--primary {
		background: var(--primary);
		color: #fff;
	}

	.button--primary:hover:enabled {
		background: var(--primary-hover);
	}

	.button--secondary {
		border-color: var(--border);
		background: var(--surface);
		color: var(--text);
	}

	.button--secondary:hover:enabled {
		background: var(--surface-muted);
	}

	.button--danger {
		background: var(--danger);
		color: #fff;
	}

	.button--danger:hover:enabled {
		background: var(--danger-hover);
	}
</style>
