export function imageDataUrl(color: string, type = 'image/png') {
	const canvas = document.createElement('canvas');
	canvas.width = canvas.height = 2;
	const context = canvas.getContext('2d')!;
	context.fillStyle = color;
	context.fillRect(0, 0, canvas.width, canvas.height);
	return canvas.toDataURL(type);
}

export function imageFile(name: string, type = 'image/png') {
	const encoded = imageDataUrl('blue', type).split(',')[1];
	const bytes = Uint8Array.from(atob(encoded), (char) => char.charCodeAt(0));
	return new File([bytes], name, { type });
}
