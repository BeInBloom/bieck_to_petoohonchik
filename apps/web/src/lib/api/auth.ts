import type { components } from '@pets/api-types';

import { ApiClient, type ApiResponse } from './client';

export type UserRole = components['schemas']['UserRole'];
export type CurrentUser = components['schemas']['UserRead'];
export type RegisterInput = components['schemas']['RegisterRequest'];
export type LoginInput = components['schemas']['LoginRequest'];
export type PasswordChangeInput = components['schemas']['PasswordChangeRequest'];
export type PasswordResetInput = components['schemas']['PasswordResetRequest'];
export type PasswordResetConfirmInput = components['schemas']['PasswordResetConfirmRequest'];

type AuthResponse = components['schemas']['AuthResponse'];

export class AuthApi {
	readonly #client: ApiClient;

	constructor(client: ApiClient = new ApiClient()) {
		this.#client = client;
	}

	public async register(input: RegisterInput): Promise<CurrentUser> {
		return (await this.registerWithResponse(input)).data;
	}

	public registerWithResponse(input: RegisterInput): Promise<ApiResponse<CurrentUser>> {
		return this.authRequest('/auth/register', input);
	}

	public async login(input: LoginInput): Promise<CurrentUser> {
		return (await this.loginWithResponse(input)).data;
	}

	public loginWithResponse(input: LoginInput): Promise<ApiResponse<CurrentUser>> {
		return this.authRequest('/auth/login', input);
	}

	public async logout(): Promise<void> {
		await this.#client.post<void>('/auth/logout');
	}

	public getCurrentUser(): Promise<CurrentUser> {
		return this.#client.get<CurrentUser>('/auth/me');
	}

	public me(): Promise<CurrentUser> {
		return this.getCurrentUser();
	}

	public async changePassword(input: PasswordChangeInput): Promise<void> {
		await this.#client.post<void>('/auth/password/change', input);
	}

	public async requestPasswordReset(input: PasswordResetInput): Promise<void> {
		await this.#client.post<void>('/auth/password/reset', input);
	}

	public async confirmPasswordReset(input: PasswordResetConfirmInput): Promise<void> {
		await this.#client.post<void>('/auth/password/reset/confirm', input);
	}

	private async authRequest(
		path: '/auth/login' | '/auth/register',
		input: LoginInput | RegisterInput
	): Promise<ApiResponse<CurrentUser>> {
		const result = await this.#client.requestWithResponse<AuthResponse>(path, {
			method: 'POST',
			body: input
		});
		return { data: result.data.user, response: result.response };
	}
}
