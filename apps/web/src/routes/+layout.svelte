<script lang="ts">
	import './layout.css';
	import favicon from '$lib/assets/favicon.svg';
	import AppShell from '$lib/ui/layout/AppShell.svelte';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();
</script>

<svelte:head><link rel="icon" href={favicon} /></svelte:head>

<AppShell user={data.user}>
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
