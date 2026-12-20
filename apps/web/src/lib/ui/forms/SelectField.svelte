<script lang="ts">
	import type { HTMLSelectAttributes } from 'svelte/elements';

	export type SelectOption = {
		value: string;
		label: string;
		disabled?: boolean;
	};

	type Props = Omit<HTMLSelectAttributes, 'id' | 'name' | 'value'> & {
		id: string;
		name: string;
		options: ReadonlyArray<SelectOption>;
		value?: string;
		placeholder?: string;
		invalid?: boolean;
	};

	let {
		id,
		name,
		options,
		value = $bindable(''),
		placeholder,
		required = false,
		disabled = false,
		invalid = false,
		class: className = '',
		'aria-describedby': describedBy,
		...rest
	}: Props = $props();
</script>

<select
	{...rest}
	{id}
	{name}
	{required}
	{disabled}
	aria-invalid={invalid ? 'true' : undefined}
	aria-describedby={describedBy}
	class={`field-control select-field ${className}`}
	bind:value
>
	{#if placeholder !== undefined}
		<option value="" disabled={required}>{placeholder}</option>
	{/if}
	{#each options as option (option.value)}
		<option value={option.value} disabled={option.disabled}>{option.label}</option>
	{/each}
</select>

<style>
	.select-field {
		appearance: auto;
		padding-right: 2rem;
	}
</style>
