<script lang="ts">
	import { resolve } from '$app/paths';
	import AuthForm from '$lib/features/auth/AuthForm.svelte';
	import AuthPanel from '$lib/features/auth/AuthPanel.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import TextField from '$lib/ui/forms/TextField.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
</script>

<svelte:head>
	<title>Новый пароль — Pets Board</title>
	<meta name="description" content="Установка нового пароля Pets Board" />
</svelte:head>

<AuthPanel
	eyebrow="Восстановление"
	title="Установить новый пароль"
	description="Введите новый пароль для своего аккаунта."
>
	{#if form?.success}
		<StatusNotice variant="success" message={form.success} />
		<p class="reset-login"><a href={resolve('/login')}>Перейти ко входу</a></p>
	{:else if data.token}
		<AuthForm
			message={form?.message}
			submitLabel="Сохранить новый пароль"
			pendingLabel="Сохраняем…"
		>
			<input type="hidden" name="token" value={data.token} />
			<FormField id="new_password" label="Новый пароль" hint="Не менее 8 символов">
				{#snippet children(hintId)}
					<TextField
						id="new_password"
						name="new_password"
						type="password"
						placeholder="Введите новый пароль"
						autocomplete="new-password"
						required
						aria-describedby={hintId}
					/>
				{/snippet}
			</FormField>
			<FormField id="password_confirmation" label="Повторите новый пароль">
				<TextField
					id="password_confirmation"
					name="password_confirmation"
					type="password"
					placeholder="Введите новый пароль ещё раз"
					autocomplete="new-password"
					required
				/>
			</FormField>
		</AuthForm>
	{:else}
		<StatusNotice
			variant="error"
			message="Ссылка для сброса пароля не содержит токен. Запросите новую ссылку."
		/>
	{/if}

	{#snippet footer()}
		<p><a href={resolve('/forgot-password')}>Запросить новую ссылку</a></p>
		<p><a href={resolve('/login')}>Вернуться ко входу</a></p>
	{/snippet}
</AuthPanel>

<style>
	.reset-login {
		margin: 0;
	}

	.reset-login a {
		color: var(--primary);
		font-weight: 600;
		text-decoration: underline;
		text-underline-offset: 0.2em;
	}
</style>
