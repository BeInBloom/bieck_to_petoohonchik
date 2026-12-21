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

	let dragging = $state(false);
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

	function updateFiles(nextFiles: File[]) {
		const transfer = new DataTransfer();
		for (const file of nextFiles) transfer.items.add(file);
		files = transfer.files;
	}

	function showDropTarget(event: DragEvent) {
		if (!event.dataTransfer?.types.includes('Files')) return;
		event.preventDefault();
		event.dataTransfer.dropEffect = disabled ? 'none' : 'copy';
		dragging = !disabled;
	}

	function addDroppedFiles(event: DragEvent) {
		event.preventDefault();
		dragging = false;
		if (disabled || !event.dataTransfer?.files.length) return;

		const dropped = Array.from(event.dataTransfer.files);
		updateFiles(multiple ? [...selectedFiles, ...dropped] : [dropped[0]]);
	}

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
	<div class="file-field__drop" class:dragging>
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
			ondragover={showDropTarget}
			ondragleave={() => (dragging = false)}
			ondrop={addDroppedFiles}
			bind:files
		/>
		<div class="file-field__prompt" aria-hidden="true">
			<svg
				width="28"
				height="28"
				viewBox="0 0 24 24"
				fill="none"
				stroke="currentColor"
				stroke-width="1.8"
				stroke-linecap="round"
				stroke-linejoin="round"
			>
				<path d="M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4" />
			</svg>
			{#if dragging}
				Отпустите {multiple ? 'файлы' : 'файл'} здесь
			{:else if multiple && selectedFiles.length}
				<span>Перетащите ещё файлы сюда или <strong>выберите заново</strong></span>
			{:else}
				<span>
					Перетащите {multiple ? 'файлы' : 'файл'} сюда или
					<strong>выберите на устройстве</strong>
				</span>
			{/if}
		</div>
	</div>

	{#if hint}
		<FieldMessage id={hintId} message={hint} />
	{/if}

	{#if selectedFiles.length > 0}
		<ul class="file-field__files" aria-label="Выбранные файлы">
			{#each selectedFiles as file, index (`${file.name}-${file.lastModified}-${index}`)}
				<li class="file-field__file">
					<span>{file.name}</span>
					<span class="file-field__size">{formatFileSize(file.size)}</span>
					<button
						type="button"
						{disabled}
						aria-label={`Убрать ${file.name}`}
						onclick={() => updateFiles(selectedFiles.filter((_, i) => i !== index))}>×</button
					>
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

	.file-field__drop {
		position: relative;
	}

	.file-field__prompt {
		display: none;
	}

	@media (scripting: enabled) {
		.file-field__input {
			position: absolute;
			inset: 0;
			width: 100%;
			height: 100%;
			opacity: 0;
			cursor: pointer;
		}

		.file-field__prompt {
			display: grid;
			justify-items: center;
			gap: 0.5rem;
			padding: 1.25rem 1rem;
			border: 2px dashed var(--lavender, var(--border));
			border-radius: var(--radius);
			color: var(--text-muted);
			font-size: 0.95rem;
			text-align: center;
		}

		.file-field__prompt svg,
		.file-field__prompt strong {
			color: var(--primary);
		}

		.file-field__input:focus-visible + .file-field__prompt {
			outline: 3px solid var(--primary);
			outline-offset: 2px;
		}

		.file-field__input:enabled:hover + .file-field__prompt,
		.dragging .file-field__prompt {
			background: var(--surface-muted);
			border-color: var(--primary);
		}

		.file-field__input:disabled + .file-field__prompt {
			opacity: 0.6;
		}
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
		align-items: center;
		gap: 0.5rem;
		min-width: 0;
	}

	.file-field__file > span:first-child {
		overflow-wrap: anywhere;
	}

	.file-field__size {
		margin-left: auto;
		flex-shrink: 0;
		color: var(--text-muted);
	}

	.file-field__file button {
		flex: none;
		width: 2.75rem;
		height: 2.75rem;
		border-radius: var(--radius);
		font-size: 1.4rem;
		cursor: pointer;
	}

	.file-field__file button:hover:enabled {
		background: var(--surface-muted);
		color: var(--danger);
	}
</style>
