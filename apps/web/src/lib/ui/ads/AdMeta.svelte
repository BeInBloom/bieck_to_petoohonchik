<script lang="ts">
	type Props = {
		categoryName?: string | null;
		publishedAt?: string | Date | null;
		createdAt?: string | Date | null;
		status?: 'active' | 'hidden' | 'deleted';
		statusLabel?: string;
		locale?: string;
	};

	let {
		categoryName,
		publishedAt,
		createdAt,
		status,
		statusLabel,
		locale = 'ru-RU'
	}: Props = $props();

	const sourceDate = $derived(publishedAt ?? createdAt ?? null);
	const parsedDate = $derived(sourceDate ? new Date(sourceDate) : null);
	const validDate = $derived(parsedDate && !Number.isNaN(parsedDate.getTime()) ? parsedDate : null);
	const defaultStatusLabel = $derived(
		status === 'hidden' ? 'Скрыто' : status === 'deleted' ? 'Удалено' : 'Опубликовано'
	);
</script>

<div class="ad-meta">
	{#if categoryName}
		<span class="ad-meta__category">{categoryName}</span>
	{/if}
	{#if validDate}
		<time class="ad-meta__date" datetime={validDate.toISOString()}>
			{new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'long', year: 'numeric' }).format(
				validDate
			)}
		</time>
	{/if}
	{#if status && status !== 'active'}
		<span class={`ad-meta__status ad-meta__status--${status}`}>
			{statusLabel ?? defaultStatusLabel}
		</span>
	{/if}
</div>

<style>
	.ad-meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 0.75rem;
		color: var(--text-muted);
		font-size: 0.8125rem;
		line-height: 1.4;
	}

	.ad-meta__category {
		color: var(--primary);
		font-weight: 600;
	}

	.ad-meta__status {
		padding: 0.15rem 0.45rem;
		border-radius: 999px;
		background: var(--surface-muted);
		color: var(--text);
		font-size: 0.75rem;
		font-weight: 600;
	}

	.ad-meta__status--hidden,
	.ad-meta__status--deleted {
		background: #fff0ed;
		color: var(--danger);
	}
</style>
