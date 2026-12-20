<script lang="ts">
	import { resolve } from '$app/paths';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import AuthPanel from '$lib/features/auth/AuthPanel.svelte';
	import type { PageProps } from './$types';

	let { form }: PageProps = $props();
</script>

<svelte:head><title>Выход — Pets Board</title></svelte:head>

<AuthPanel
	eyebrow="Аккаунт"
	title="Выход из аккаунта"
	description="Для выхода используйте кнопку «Выйти» в верхнем меню."
>
	{#if form?.message}
		<StatusNotice variant="error" message={form.message} />
	{/if}
	{#snippet footer()}
		<p><a href={resolve('/')}>Вернуться к объявлениям</a></p>
	{/snippet}
</AuthPanel>
