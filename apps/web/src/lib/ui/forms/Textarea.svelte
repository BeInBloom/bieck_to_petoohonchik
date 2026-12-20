<script lang="ts">
	import type { HTMLTextareaAttributes } from 'svelte/elements';

	type Props = Omit<HTMLTextareaAttributes, 'id' | 'name' | 'value'> & {
		id: string;
		name: string;
		value?: string;
		invalid?: boolean;
	};

	let {
		id,
		name,
		value = $bindable(''),
		placeholder = '',
		rows = 5,
		required = false,
		disabled = false,
		readonly = false,
		invalid = false,
		class: className = '',
		'aria-describedby': describedBy,
		...rest
	}: Props = $props();
</script>

<textarea
	{...rest}
	{id}
	{name}
	{placeholder}
	{rows}
	{required}
	{disabled}
	{readonly}
	aria-invalid={invalid ? 'true' : undefined}
	aria-describedby={describedBy}
	class={`field-control textarea ${className}`}
	bind:value
></textarea>

<style>
	.textarea {
		min-height: 7rem;
		resize: vertical;
		line-height: 1.5;
	}
</style>
