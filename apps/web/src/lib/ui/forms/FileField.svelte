<script lang="ts">
	import type { HTMLInputAttributes } from 'svelte/elements';
	import FieldMessage from './FieldMessage.svelte';

	type Props = Omit<
		HTMLInputAttributes,
		'id' | 'name' | 'type' | 'value' | 'files' | 'accept' | 'multiple'
	> & {
		id: string;
		name: string;
		files?: FileList;
		accept?: string;
		multiple?: boolean;
		maxFiles?: number;
		maxFileSize?: number;
		hint?: string;
	};

	let {
		id,
		name,
		files = $bindable<FileList | undefined>(undefined),
		accept = 'image/jpeg,image/png,image/webp',
		multiple = true,
		maxFiles = 10,
		maxFileSize = 5 * 1024 * 1024,
		required = false,
		disabled = false,
		hint = 'JPEG, PNG или WebP; до 10 файлов, каждый до 5 МБ.',
		class: className = '',
		'aria-describedby': describedBy,
		...rest
	}: Props = $props();

	const selectedFiles = $derived(files ? Array.from(files) : []);
	const validationMessage = $derived.by(() => {
		if (selectedFiles.length > maxFiles) {
			return `Можно выбрать не более ${maxFiles} ${formatFileCount(maxFiles)}.`;
		}

		if (selectedFiles.some((file) => file.size > maxFileSize)) {
			return `Каждый файл должен быть не больше ${formatFileSize(maxFileSize)}.`;
		}

		const acceptedTypes = accept.split(',').map((type) => type.trim().toLowerCase());
		if (selectedFiles.some((file) => !isAccepted(file, acceptedTypes))) {
			return 'Выбран файл неподдерживаемого типа.';
		}

		return '';
	});
	const hintId = $derived(`${id}-hint`);
	const errorId = $derived(`${id}-validation-error`);
	const descriptions = $derived(
		[describedBy, hint ? hintId : '', validationMessage ? errorId : ''].filter(Boolean).join(' ') ||
			undefined
	);

	function isAccepted(file: File, acceptedTypes: string[]): boolean {
		const fileType = file.type.toLowerCase();
		return acceptedTypes.some((acceptedType) => {
			if (acceptedType.endsWith('/*')) {
				return fileType.startsWith(acceptedType.slice(0, -1));
			}
			if (acceptedType.startsWith('.')) {
				return file.name.toLowerCase().endsWith(acceptedType);
			}
			return fileType === acceptedType;
		});
	}

	function formatFileCount(count: number): string {
		const lastTwoDigits = count % 100;
		const lastDigit = count % 10;
		if (lastTwoDigits >= 11 && lastTwoDigits <= 14) return 'файлов';
		if (lastDigit === 1) return 'файл';
		if (lastDigit >= 2 && lastDigit <= 4) return 'файла';
		return 'файлов';
	}

	function formatFileSize(bytes: number): string {
		if (bytes >= 1024 * 1024) return `${Math.round(bytes / (1024 * 1024))} МБ`;
		if (bytes >= 1024) return `${Math.round(bytes / 1024)} КБ`;
		return `${bytes} Б`;
	}
</script>

<div class={`file-field ${className}`}>
	<input
		{...rest}
		{id}
		{name}
		type="file"
		{accept}
		{multiple}
		{required}
		{disabled}
		class="field-control file-field__input"
		aria-invalid={validationMessage ? 'true' : undefined}
		aria-describedby={descriptions}
		bind:files
	/>

	{#if hint}
		<FieldMessage id={hintId} message={hint} />
	{/if}

	{#if selectedFiles.length > 0}
		<ul class="file-field__files" aria-label="Выбранные файлы">
			{#each selectedFiles as file, index (`${file.name}-${file.lastModified}-${index}`)}
				<li class="file-field__file">
					<span>{file.name}</span>
					<span class="file-field__size">{formatFileSize(file.size)}</span>
				</li>
			{/each}
		</ul>
	{/if}

	{#if validationMessage}
		<FieldMessage id={errorId} variant="error" message={validationMessage} />
	{/if}
</div>

<style>
	.file-field {
		display: grid;
		gap: 0.5rem;
	}

	.file-field__input {
		height: auto;
		padding: 0.55rem;
	}

	.file-field__input::file-selector-button {
		margin-right: 0.75rem;
		padding: 0.45rem 0.7rem;
		border: 0;
		border-radius: calc(var(--radius) - 3px);
		background: var(--surface-muted);
		color: var(--text);
		font: inherit;
		font-size: 0.875rem;
		font-weight: 600;
		cursor: pointer;
	}

	.file-field__files {
		display: grid;
		gap: 0.35rem;
		margin: 0;
		padding: 0;
		list-style: none;
		font-size: 0.875rem;
	}

	.file-field__file {
		display: flex;
		justify-content: space-between;
		gap: 1rem;
		min-width: 0;
	}

	.file-field__file > span:first-child {
		overflow-wrap: anywhere;
	}

	.file-field__size {
		flex-shrink: 0;
		color: var(--text-muted);
	}
</style>
