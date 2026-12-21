<script lang="ts">
	/* eslint-disable svelte/no-navigation-without-resolve */
	import { getPaginationItems } from './pagination';

	type Props = {
		currentPage: number;
		totalPages: number;
		getHref: (page: number) => string;
		label?: string;
		siblingCount?: number;
	};

	let { currentPage, totalPages, getHref, label = 'Пагинация', siblingCount = 1 }: Props = $props();

	const safeCurrentPage = $derived(Math.max(1, Math.min(currentPage, totalPages)));
	const items = $derived(getPaginationItems(safeCurrentPage, totalPages, siblingCount));
</script>

{#if totalPages > 1}
	<nav class="pagination" aria-label={label}>
		<ul class="pagination__items">
			<li>
				{#if safeCurrentPage > 1}
					<a
						class="pagination__link pagination__link--direction"
						href={getHref(safeCurrentPage - 1)}
						aria-label="Предыдущая страница"
						rel="prev"
					>
						<span aria-hidden="true">←</span><span class="pagination__direction-label">Назад</span>
					</a>
				{:else}
					<span class="pagination__link pagination__link--disabled" aria-disabled="true">
						<span aria-hidden="true">←</span><span class="pagination__direction-label">Назад</span>
					</span>
				{/if}
			</li>

			{#each items as item (item.type === 'page' ? item.page : item.key)}
				<li>
					{#if item.type === 'ellipsis'}
						<span class="pagination__ellipsis" aria-hidden="true">…</span>
					{:else}
						<a
							class="pagination__link pagination__link--page"
							href={getHref(item.page)}
							aria-label={safeCurrentPage === item.page
								? `Страница ${item.page}, текущая`
								: `Страница ${item.page}`}
							aria-current={safeCurrentPage === item.page ? 'page' : undefined}
						>
							{item.page}
						</a>
					{/if}
				</li>
			{/each}

			<li>
				{#if safeCurrentPage < totalPages}
					<a
						class="pagination__link pagination__link--direction"
						href={getHref(safeCurrentPage + 1)}
						aria-label="Следующая страница"
						rel="next"
					>
						<span class="pagination__direction-label">Вперёд</span><span aria-hidden="true">→</span>
					</a>
				{:else}
					<span class="pagination__link pagination__link--disabled" aria-disabled="true">
						<span class="pagination__direction-label">Вперёд</span><span aria-hidden="true">→</span>
					</span>
				{/if}
			</li>
		</ul>
	</nav>
{/if}

<style>
	.pagination {
		overflow-x: auto;
		padding: 0.2rem;
	}

	.pagination__items {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.3rem;
		min-width: max-content;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.pagination__link {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.35rem;
		min-width: 2.75rem;
		min-height: 2.75rem;
		padding: 0.45rem 0.65rem;
		border: 1px solid transparent;
		border-radius: calc(var(--radius) - 2px);
		font-size: 0.875rem;
		line-height: 1;
	}

	.pagination__link--page:hover {
		border-color: var(--border);
		background: var(--surface-muted);
	}

	.pagination__link[aria-current='page'] {
		border-color: var(--primary);
		background: var(--primary);
		color: #fff;
		font-weight: 700;
	}

	.pagination__link--direction {
		border-color: var(--border);
		background: var(--surface);
	}

	.pagination__link--disabled {
		color: color-mix(in srgb, var(--text-muted) 55%, transparent);
		cursor: not-allowed;
	}

	.pagination__ellipsis {
		display: grid;
		place-items: center;
		min-width: 1.5rem;
		color: var(--text-muted);
	}

	@media (max-width: 479px) {
		.pagination__direction-label {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip: rect(0 0 0 0);
			clip-path: inset(50%);
			white-space: nowrap;
		}
	}
</style>
