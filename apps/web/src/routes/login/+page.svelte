<script lang="ts">
	import { resolve } from '$app/paths';
	import AuthForm from '$lib/features/auth/AuthForm.svelte';
	import AuthPanel from '$lib/features/auth/AuthPanel.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import TextField from '$lib/ui/forms/TextField.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const next = $derived(form && 'next' in form ? form.next : data.next);
</script>

<svelte:head>
	<title>Вход — Pets Board</title>
	<meta name="description" content="Вход в аккаунт Pets Board" />
</svelte:head>

<AuthPanel
	eyebrow="Вход"
	title="Войти в аккаунт"
	description="Продолжайте работу с объявлениями и своим аккаунтом."
>
	<AuthForm message={form?.message} submitLabel="Войти" pendingLabel="Входим…">
		<input type="hidden" name="next" value={next} />
		<FormField id="email" label="Email">
			<TextField
				id="email"
				name="email"
				type="email"
				value={form && 'email' in form ? form.email : ''}
				placeholder="user@example.com"
				autocomplete="email"
				required
			/>
		</FormField>
		<FormField id="password" label="Пароль">
			<TextField
				id="password"
				name="password"
				type="password"
				placeholder="Введите пароль"
				autocomplete="current-password"
				required
			/>
		</FormField>
	</AuthForm>

	{#snippet footer()}
		<p><a href={resolve('/forgot-password')}>Забыли пароль?</a></p>
		<p>
			Нет аккаунта?
			<a href={resolve(`/register?next=${encodeURIComponent(next)}` as '/register')}
				>Зарегистрироваться</a
			>
		</p>
	{/snippet}
</AuthPanel>
