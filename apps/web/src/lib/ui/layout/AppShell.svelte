<script lang="ts">
	import type { CurrentUser } from '$lib/api/auth';
	import type { Snippet } from 'svelte';
	import AppHeader from './AppHeader.svelte';

	type Props = {
		user?: CurrentUser | null;
		logout?: Snippet;
		children: Snippet;
	};

	let { user = null, logout, children }: Props = $props();
</script>

<div class="app-shell">
	<a class="skip-link" href="#main-content">Перейти к содержимому</a>
	<AppHeader {user} {logout} />

	<main id="main-content" class="app-shell__main" tabindex="-1">
		{@render children()}
	</main>
</div>
