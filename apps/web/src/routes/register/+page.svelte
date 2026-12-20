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
	<title>Регистрация — Pets Board</title>
	<meta name="description" content="Создание аккаунта Pets Board" />
</svelte:head>

<AuthPanel
	eyebrow="Регистрация"
	title="Создать аккаунт"
	description="Публикуйте объявления и управляйте ими в личном кабинете."
>
	<AuthForm message={form?.message} submitLabel="Создать аккаунт" pendingLabel="Создаём аккаунт…">
		<input type="hidden" name="next" value={next} />
		<FormField id="display_name" label="Имя">
			<TextField
				id="display_name"
				name="display_name"
				value={form && 'displayName' in form ? form.displayName : ''}
				placeholder="Как к вам обращаться"
				autocomplete="name"
				required
			/>
		</FormField>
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
		<FormField id="password" label="Пароль" hint="Не менее 8 символов">
			{#snippet children(hintId)}
				<TextField
					id="password"
					name="password"
					type="password"
					placeholder="Придумайте пароль"
					autocomplete="new-password"
					required
					aria-describedby={hintId}
				/>
			{/snippet}
		</FormField>
		<FormField id="password_confirmation" label="Повторите пароль">
			<TextField
				id="password_confirmation"
				name="password_confirmation"
				type="password"
				placeholder="Введите пароль ещё раз"
				autocomplete="new-password"
				required
			/>
		</FormField>
	</AuthForm>

	{#snippet footer()}
		<p>
			Уже есть аккаунт?
			<a href={resolve(`/login?next=${encodeURIComponent(next)}` as '/login')}>Войти</a>
		</p>
	{/snippet}
</AuthPanel>
