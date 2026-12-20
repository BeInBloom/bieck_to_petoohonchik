<script lang="ts">
	import type { Snippet } from 'svelte';
	import Button from '../forms/Button.svelte';

	type Props = {
		open?: boolean;
		title: string;
		description?: string;
		confirmLabel?: string;
		cancelLabel?: string;
		variant?: 'primary' | 'danger';
		busy?: boolean;
		onconfirm: () => void;
		oncancel?: () => void;
		children?: Snippet;
	};

	let {
		open = $bindable(false),
		title,
		description,
		confirmLabel = 'Подтвердить',
		cancelLabel = 'Отмена',
		variant = 'danger',
		busy = false,
		onconfirm,
		oncancel,
		children
	}: Props = $props();

	let dialog: HTMLDialogElement;
	const baseId = $props.id();
	const titleId = `${baseId}-title`;
	const descriptionId = `${baseId}-description`;

	$effect(() => {
		if (!dialog) return;
		if (open && !dialog.open) dialog.showModal();
		else if (!open && dialog.open) dialog.close();
	});

	function requestClose() {
		if (busy) return;
		open = false;
		oncancel?.();
	}

	function handleCancel(event: Event) {
		event.preventDefault();
		requestClose();
	}

	function handleClose() {
		if (open) {
			open = false;
			oncancel?.();
		}
	}

	function handleBackdropClick(event: MouseEvent) {
		if (event.target === event.currentTarget) requestClose();
	}
</script>

<dialog
	bind:this={dialog}
	class="confirm-dialog"
	aria-labelledby={titleId}
	aria-describedby={description || children ? descriptionId : undefined}
	aria-modal="true"
	oncancel={handleCancel}
	onclose={handleClose}
	onclick={handleBackdropClick}
>
	<div class="confirm-dialog__content">
		<h2 id={titleId} class="confirm-dialog__title">{title}</h2>
		{#if children}
			<div id={descriptionId} class="confirm-dialog__description">{@render children()}</div>
		{:else if description}
			<p id={descriptionId} class="confirm-dialog__description">{description}</p>
		{/if}
		<div class="confirm-dialog__actions">
			<Button variant="secondary" disabled={busy} onclick={requestClose}>{cancelLabel}</Button>
			<Button {variant} disabled={busy} onclick={onconfirm}>
				{busy ? 'Выполняем…' : confirmLabel}
			</Button>
		</div>
	</div>
</dialog>

<style>
	.confirm-dialog {
		width: min(28rem, calc(100% - 2rem));
		max-height: calc(100dvh - 2rem);
		margin: auto;
		padding: 0;
		overflow: auto;
		border: 1px solid var(--border);
		border-radius: calc(var(--radius) + 4px);
		background: var(--surface);
		color: var(--text);
		box-shadow: 0 20px 50px rgb(16 24 40 / 0.22);
	}

	.confirm-dialog::backdrop {
		background: rgb(24 33 49 / 0.55);
		backdrop-filter: blur(2px);
	}

	.confirm-dialog__content {
		padding: 1.5rem;
	}

	.confirm-dialog__title {
		margin: 0;
		font-size: 1.3rem;
		line-height: 1.3;
		overflow-wrap: anywhere;
	}

	.confirm-dialog__description {
		margin: 0.75rem 0 0;
		color: var(--text-muted);
		line-height: 1.55;
		overflow-wrap: anywhere;
	}

	.confirm-dialog__actions {
		display: flex;
		flex-wrap: wrap-reverse;
		justify-content: flex-end;
		gap: 0.75rem;
		margin-top: 1.5rem;
	}

	@media (max-width: 479px) {
		.confirm-dialog__content {
			padding: 1.25rem;
		}

		.confirm-dialog__actions {
			display: grid;
			grid-template-columns: 1fr;
		}
	}
</style>
