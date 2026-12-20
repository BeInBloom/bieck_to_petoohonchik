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
	<title>Смена пароля — Pets Board</title>
	<meta name="description" content="Смена пароля аккаунта Pets Board" />
</svelte:head>

<AuthPanel
	eyebrow="Безопасность"
	title="Сменить пароль"
	description="После смены пароля вы останетесь в текущем аккаунте на этом устройстве."
>
	<AuthForm
		message={form?.message}
		success={form?.success}
		submitLabel="Изменить пароль"
		pendingLabel="Изменяем пароль…"
	>
		<FormField id="current_password" label="Текущий пароль">
			<TextField
				id="current_password"
				name="current_password"
				type="password"
				placeholder="Введите текущий пароль"
				autocomplete="current-password"
				required
			/>
		</FormField>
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

	{#snippet footer()}
		<p>
			<a href={resolve('/account')}>Вернуться в личный кабинет</a>
		</p>
	{/snippet}
</AuthPanel>
