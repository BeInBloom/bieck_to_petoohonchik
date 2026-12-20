<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import type { SubmitFunction } from '@sveltejs/kit';
	import type { Category } from '$lib/api/categories';
	import Button from '$lib/ui/forms/Button.svelte';
	import { categoryRows, type CategoryDeleteResult } from './categories';

	let {
		categories,
		form = null
	}: {
		categories: readonly Category[];
		form?: CategoryDeleteResult | null;
	} = $props();

	let pendingSlug = $state<string | null>(null);
	const rows = $derived(categoryRows(categories));

	const submit: SubmitFunction = ({ formData, cancel }) => {
		if (pendingSlug !== null) return cancel();
		const slug = formData.get('slug');
		pendingSlug = typeof slug === 'string' ? slug : '';
		return async ({ update }) => {
			try {
				await update();
			} finally {
				pendingSlug = null;
			}
		};
	};
</script>

<ul class="category-list">
	{#each rows as row (row.category.id)}
		<li class:child={row.depth === 1} class="category-list__item">
			<div class="category-row">
				<div class="category-row__content">
					<div class="category-row__heading">
						<h2>{row.category.name}</h2>
						{#if row.depth === 1}<span class="category-row__badge">Подкатегория</span>{/if}
					</div>
					<p class="category-row__slug">/{row.category.slug}</p>
					{#if row.hasChildren}
						<p class="category-row__hint">Содержит дочерние категории</p>
					{/if}
				</div>
				<div class="category-row__actions">
					<a
						class="category-row__edit"
						href={resolve('/staff/categories/[slug]/edit', { slug: row.category.slug })}
					>
						Редактировать<span class="sr-only"> {row.category.name}</span>
					</a>
					<details open={form?.slug === row.category.slug && !form.deleted}>
						<summary>Удалить<span class="sr-only"> {row.category.name}</span></summary>
						<div class="delete-confirmation">
							<p>Удалить категорию «{row.category.name}»? Это действие нельзя отменить.</p>
							{#if form?.slug === row.category.slug && !form.deleted}
								<p class="delete-confirmation__error" role="alert">{form.message}</p>
							{/if}
							<form method="post" action="?/delete" use:enhance={submit}>
								<input type="hidden" name="slug" value={row.category.slug} />
								<Button type="submit" variant="danger" disabled={pendingSlug !== null}>
									{pendingSlug === row.category.slug ? 'Удаляем…' : 'Подтвердить удаление'}
								</Button>
							</form>
						</div>
					</details>
				</div>
			</div>
		</li>
	{/each}
</ul>

<style>
	.category-list {
		display: grid;
		gap: 0.75rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.category-list__item.child {
		margin-left: clamp(0.75rem, 4vw, 2.5rem);
	}

	.category-row {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
		padding: 1.1rem 1.2rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.child .category-row {
		border-left: 3px solid var(--border);
	}

	.category-row__content {
		min-width: 0;
	}

	.category-row__heading {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.55rem;
	}

	.category-row h2 {
		margin: 0;
		font-size: 1.05rem;
		overflow-wrap: anywhere;
	}

	.category-row__badge {
		padding: 0.15rem 0.45rem;
		border-radius: 999px;
		background: var(--surface-muted);
		color: var(--text-muted);
		font-size: 0.75rem;
	}

	.category-row__slug,
	.category-row__hint {
		margin: 0.3rem 0 0;
		color: var(--text-muted);
		font-size: 0.875rem;
		overflow-wrap: anywhere;
	}

	.category-row__actions {
		display: flex;
		flex-shrink: 0;
		align-items: flex-start;
		gap: 0.4rem;
	}

	.category-row__edit,
	summary {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		padding: 0.55rem 0.65rem;
		border-radius: var(--radius);
		font-size: 0.875rem;
		font-weight: 600;
	}

	.category-row__edit {
		color: var(--primary);
	}

	.category-row__edit:hover {
		background: var(--surface-muted);
	}

	details {
		position: relative;
	}

	summary {
		color: var(--danger);
		cursor: pointer;
		list-style-position: inside;
	}

	summary:hover {
		background: var(--surface-muted);
	}

	.delete-confirmation {
		position: absolute;
		top: calc(100% + 0.4rem);
		right: 0;
		z-index: 2;
		width: min(22rem, calc(100vw - 4rem));
		padding: 1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
		box-shadow: var(--shadow-md);
	}

	.delete-confirmation p {
		margin: 0 0 0.85rem;
		line-height: 1.5;
	}

	.delete-confirmation__error {
		color: var(--danger);
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		padding: 0;
		margin: -1px;
		overflow: hidden;
		clip: rect(0, 0, 0, 0);
		white-space: nowrap;
		border: 0;
	}

	@media (max-width: 639px) {
		.category-row {
			flex-direction: column;
		}

		.category-row__actions {
			width: 100%;
			justify-content: space-between;
		}
	}
</style>
