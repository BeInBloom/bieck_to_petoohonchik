<script lang="ts">
	import { enhance } from '$app/forms';
	import type { SubmitFunction } from '@sveltejs/kit';
	import Button from '$lib/ui/forms/Button.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import TextField from '$lib/ui/forms/TextField.svelte';
	import PageContainer from '$lib/ui/layout/PageContainer.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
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

<PageContainer narrow={true}>
	<section class="login-page">
		<div class="login-panel">
			<header class="login-panel__header">
				{#if data.user}
					<p class="login-panel__eyebrow">Аккаунт</p>
					<h1 class="login-panel__title">Вы вошли в аккаунт</h1>
					<p class="login-panel__description">{data.user.email}</p>
				{:else}
					<p class="login-panel__eyebrow">Вход</p>
					<h1 class="login-panel__title">Войти в аккаунт</h1>
					<p class="login-panel__description">
						Продолжай работу с объявлениями и пользовательскими действиями.
					</p>
				{/if}
			</header>

			<form
				method="post"
				action={data.user ? '?/logout' : '?/login'}
				class="login-form"
				use:enhance={submit}
			>
				{#if !data.user}
					<FormField id="email" label="Email">
						<TextField
							id="email"
							name="email"
							type="email"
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
				{/if}
				{#if form?.message && !data.authUnavailable}
					<p class="login-form__error" role="alert">{form.message}</p>
				{/if}
				<div class="login-form__actions">
					<Button type="submit" disabled={submitting}>
						{#if data.user}
							{submitting ? 'Выходим…' : 'Выйти'}
						{:else}
							{submitting ? 'Входим…' : 'Войти'}
						{/if}
					</Button>
				</div>
			</form>
		</div>
	</section>
</PageContainer>

<style>
	.login-page {
		padding: 2rem 0 4rem;
	}

	.login-panel {
		display: grid;
		gap: 1.5rem;
		padding: 1.5rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.login-panel__header {
		display: grid;
		gap: 0.5rem;
	}

	.login-panel__eyebrow {
		margin: 0;
		font-size: 0.875rem;
		font-weight: 600;
		color: var(--primary);
	}

	.login-panel__title {
		margin: 0;
		font-size: clamp(1.75rem, 4vw, 2.25rem);
		line-height: 1.1;
	}

	.login-panel__description {
		margin: 0;
		color: var(--text-muted);
		line-height: 1.5;
	}

	.login-form {
		display: grid;
		gap: 1rem;
	}

	.login-form__actions {
		padding-top: 0.5rem;
	}

	.login-form__error {
		color: #a12621;
	}

	@media (min-width: 640px) {
		.login-page {
			padding-top: 3rem;
		}

		.login-panel {
			padding: 2rem;
		}
	}
</style>
