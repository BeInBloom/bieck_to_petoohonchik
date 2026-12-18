<script lang="ts">
	import { resolve } from '$app/paths';
	import type { CurrentUser } from '$lib/api/auth';

	let { user = null }: { user?: CurrentUser | null } = $props();
</script>

<header class="app-header">
	<div class="app-header__inner">
		<a class="app-header__brand" href={resolve('/')}>Pets Board</a>
		{#if user}
			<span class="app-header__user">{user.display_name}</span>
		{/if}
	</div>
</header>
