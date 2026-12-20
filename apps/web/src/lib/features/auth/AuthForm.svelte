<script lang="ts">
	import { enhance } from '$app/forms';
	import type { SubmitFunction } from '@sveltejs/kit';
	import type { Snippet } from 'svelte';
	import Button from '$lib/ui/forms/Button.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';

	let {
		action,
		message,
		success,
		submitLabel,
		pendingLabel,
		children
	}: {
		action?: string;
		message?: string;
		success?: string;
		submitLabel: string;
		pendingLabel: string;
		children: Snippet;
	} = $props();
	let submitting = $state(false);

	const submit: SubmitFunction = ({ cancel }) => {
		if (submitting) return cancel();
		submitting = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				submitting = false;
			}
		};
	};
</script>

<form class="auth-form" method="post" {action} use:enhance={submit} aria-busy={submitting}>
	{@render children()}

	{#if message}
		<StatusNotice variant="error" {message} />
	{:else if success}
		<StatusNotice variant="success" message={success} />
	{/if}

	<Button type="submit" disabled={submitting}>
		{submitting ? pendingLabel : submitLabel}
	</Button>
</form>

<style>
	.auth-form {
		display: grid;
		gap: 1rem;
	}

	.auth-form :global(.button) {
		width: 100%;
		margin-top: 0.5rem;
	}
</style>
