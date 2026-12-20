<script lang="ts">
	import { resolve } from '$app/paths';
	import AuthForm from '$lib/features/auth/AuthForm.svelte';
	import AuthPanel from '$lib/features/auth/AuthPanel.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import TextField from '$lib/ui/forms/TextField.svelte';
	import type { PageProps } from './$types';

	let { form }: PageProps = $props();
</script>

<svelte:head>
	<title>Восстановление пароля — Pets Board</title>
	<meta name="description" content="Восстановление пароля Pets Board" />
</svelte:head>

<AuthPanel
	eyebrow="Восстановление"
	title="Забыли пароль?"
	description="Укажите email. Мы отправим ссылку для сброса пароля, если аккаунт существует."
>
	<AuthForm
		message={form?.message}
		success={form?.success}
		submitLabel="Отправить ссылку"
		pendingLabel="Отправляем…"
	>
		<FormField id="email" label="Email">
			<TextField
				id="email"
				name="email"
				type="email"
				value={form?.email ?? ''}
				placeholder="user@example.com"
				autocomplete="email"
				required
			/>
		</FormField>
	</AuthForm>

	{#snippet footer()}
		<p><a href={resolve('/login')}>Вернуться ко входу</a></p>
	{/snippet}
</AuthPanel>
