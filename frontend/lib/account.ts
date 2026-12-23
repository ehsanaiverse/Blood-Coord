import { api } from "@/lib/api";

export type AccountRole = "donor" | "requester";

function basePath(role: AccountRole): string {
  return role === "donor" ? "/auth" : "/requester-auth";
}

export const accountApi = {
  async requestAccountDeletion(
    role: AccountRole,
    signal?: AbortSignal
  ): Promise<{ message: string; email: string }> {
    return api.post<{ message: string; email: string }>(
      `${basePath(role)}/request-account-deletion`,
      undefined,
      signal
    );
  },

  async verifyAccountDeletionCode(
    role: AccountRole,
    code: string,
    signal?: AbortSignal
  ): Promise<{ message: string; verified: boolean }> {
    return api.post<{ message: string; verified: boolean }>(
      `${basePath(role)}/verify-account-deletion`,
      { code },
      signal
    );
  },

  async confirmAccountDeletion(
    role: AccountRole,
    code: string,
    signal?: AbortSignal
  ): Promise<{ message: string }> {
    return api.post<{ message: string }>(
      `${basePath(role)}/confirm-account-deletion`,
      { code },
      signal
    );
  },
};
