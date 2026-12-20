<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import type { SubmitFunction } from '@sveltejs/kit';
	import type { Category } from '$lib/api/categories';
	import Button from '$lib/ui/forms/Button.svelte';
	import FieldMessage from '$lib/ui/forms/FieldMessage.svelte';
	import FormField from '$lib/ui/forms/FormField.svelte';
	import SelectField from '$lib/ui/forms/SelectField.svelte';
	import StatusNotice from '$lib/ui/feedback/StatusNotice.svelte';
	import {
		categoryParentOptions,
		categorySlugHint,
		categorySlugPattern,
		type CategoryFormFailure,
		type CategoryFormValues
	} from './categories';

	let {
		categories,
		category = null,
		form = null,
		submitLabel = 'Сохранить категорию'
	}: {
		categories: readonly Category[];
		category?: Category | null;
		form?: CategoryFormFailure | null;
		submitLabel?: string;
	} = $props();

	let submitting = $state(false);
	const values = $derived<CategoryFormValues>(
		form?.values ?? {
			name: category?.name ?? '',
			slug: category?.slug ?? '',
			parent_id: category?.parent_id ? String(category.parent_id) : ''
		}
	);
	const parentOptions = $derived([
		{ value: '', label: 'Корневая категория' },
		...categoryParentOptions(categories, category?.id)
	]);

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

<form method="post" class="category-form" use:enhance={submit}>
	{#if form?.message}
		<StatusNotice variant="error" message={form.message} />
	{/if}

	<div>
		<FormField id="name" label="Название" hint="Понятное название раздела для посетителей.">
			{#snippet children(hintId)}
				<input
					class="field-control"
					id="name"
					name="name"
					value={values.name}
					maxlength="128"
					required
					disabled={submitting}
					aria-invalid={form?.fieldErrors.name ? 'true' : undefined}
					aria-describedby={[hintId, form?.fieldErrors.name ? 'name-error' : undefined]
						.filter(Boolean)
						.join(' ') || undefined}
				/>
			{/snippet}
		</FormField>
		{#if form?.fieldErrors.name}
			<FieldMessage id="name-error" variant="error" message={form.fieldErrors.name[0]} />
		{/if}
	</div>

	<div>
		<FormField id="slug" label="Slug" hint={categorySlugHint}>
			{#snippet children(hintId)}
				<input
					class="field-control"
					id="slug"
					name="slug"
					pattern={categorySlugPattern.source}
					value={values.slug}
					maxlength="128"
					required
					disabled={submitting}
					aria-invalid={form?.fieldErrors.slug ? 'true' : undefined}
					aria-describedby={[hintId, form?.fieldErrors.slug ? 'slug-error' : undefined]
						.filter(Boolean)
						.join(' ') || undefined}
				/>
			{/snippet}
		</FormField>
		{#if form?.fieldErrors.slug}
			<FieldMessage id="slug-error" variant="error" message={form.fieldErrors.slug[0]} />
		{/if}
	</div>

	<div>
		<FormField
			id="parent_id"
			label="Родительская категория"
			hint="Оставьте корневой уровень или выберите одну родительскую категорию."
		>
			{#snippet children(hintId)}
				<SelectField
					id="parent_id"
					name="parent_id"
					options={parentOptions}
					value={values.parent_id}
					disabled={submitting}
					invalid={Boolean(form?.fieldErrors.parent_id)}
					aria-describedby={[hintId, form?.fieldErrors.parent_id ? 'parent-error' : undefined]
						.filter(Boolean)
						.join(' ') || undefined}
				/>
			{/snippet}
		</FormField>
		{#if form?.fieldErrors.parent_id}
			<FieldMessage id="parent-error" variant="error" message={form.fieldErrors.parent_id[0]} />
		{/if}
	</div>

	<div class="category-form__actions">
		<Button type="submit" disabled={submitting}>
			{submitting ? 'Сохраняем…' : submitLabel}
		</Button>
		<a href={resolve('/staff/categories')}>Отмена</a>
	</div>
</form>

<style>
	.category-form {
		display: grid;
		gap: 1.2rem;
		max-width: 38rem;
		padding: 1.4rem;
		border: 1px solid var(--border);
		border-radius: calc(var(--radius) + 4px);
		background: var(--surface);
		box-shadow: var(--shadow-sm);
	}

	.category-form__actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.85rem;
		padding-top: 0.25rem;
	}

	.category-form__actions a {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		padding: 0.65rem 0.8rem;
		color: var(--text-muted);
		font-weight: 600;
	}

	.category-form__actions a:hover {
		color: var(--text);
	}
</style>
