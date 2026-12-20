<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import type { SubmitFunction } from '@sveltejs/kit';
	import './layout.css';
	import favicon from '$lib/assets/favicon.svg';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import AppShell from '$lib/ui/layout/AppShell.svelte';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();
	let loggingOut = $state(false);
	let logoutError = $state('');

	const submitLogout: SubmitFunction<Record<string, never>, { message: string }> = ({ cancel }) => {
		if (loggingOut) return cancel();
		logoutError = '';
		loggingOut = true;
		return async ({ result, update }) => {
			try {
				if (result.type === 'failure') {
					logoutError = result.data?.message ?? 'Не удалось выйти. Попробуйте ещё раз.';
					return;
				}
				await update();
			} finally {
				loggingOut = false;
			}
		};
	};
</script>

<svelte:head><link rel="icon" href={favicon} /></svelte:head>

<AppShell user={data.user}>
	{#snippet logout()}
		<form
			class="app-header__logout"
			method="post"
			action={resolve('/logout')}
			use:enhance={submitLogout}
		>
			<button type="submit" disabled={loggingOut}>
				{loggingOut ? 'Выходим…' : 'Выйти'}
			</button>
		</form>
	{/snippet}

	{#if logoutError}
		<StatusNotice variant="error" message={logoutError} />
	{/if}
	{#if data.authUnavailable}
		<p class="auth-warning" role="status">Авторизация временно недоступна. Попробуйте позже.</p>
	{/if}
	{@render children()}
</AppShell>

<style>
	.auth-warning {
		text-align: center;
		color: var(--text-muted);
		padding: 0 1rem;
	}
</style>
