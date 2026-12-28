import { api } from "@/lib/api";
import type { BloodRequest, BloodRequestCreate, DonorRequest } from "@/types";

export interface DonorInfo {
  public_id: string;
  name: string;
  blood_group: string;
  address: string;
  eligible_status: boolean;
  available_to_donate: boolean;
  previous_status?: string | null;
}

export interface AvailableDonorsResponse {
  exact_match: DonorInfo[];
  compatible: DonorInfo[];
  request_blood_type: string;
}

export const requestsApi = {
  async create(data: BloodRequestCreate, signal?: AbortSignal): Promise<BloodRequest> {
    return api.post<BloodRequest>("/requests", data, signal);
  },

  async listMine(signal?: AbortSignal): Promise<BloodRequest[]> {
    return api.get<BloodRequest[]>("/requests/me", signal);
  },

  async updateStatus(
    requestPublicId: string,
    status: "FULFILLED" | "CLOSED",
    donorPublicId?: string,
    signal?: AbortSignal
  ): Promise<BloodRequest> {
    return api.patch<BloodRequest>(
      `/requests/${requestPublicId}/status`,
      { status, ...(donorPublicId ? { donor_public_id: donorPublicId } : {}) },
      signal
    );
  },

  async getAvailableDonors(requestPublicId: string, signal?: AbortSignal): Promise<AvailableDonorsResponse> {
    return api.get<AvailableDonorsResponse>(`/requests/${requestPublicId}/available-donors`, signal);
  },

  async notifyDonors(requestPublicId: string, donorPublicIds: string[], signal?: AbortSignal): Promise<{ notified: number }> {
    return api.post<{ notified: number }>(
      `/requests/${requestPublicId}/notify-donors`,
      { donor_public_ids: donorPublicIds },
      signal
    );
  },

  async sendRequest(bloodRequestPublicId: string, donorPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    const params = new URLSearchParams({
      blood_request_public_id: bloodRequestPublicId,
      donor_public_id: donorPublicId,
    });
    return api.post<DonorRequest>(`/donor-requests?${params.toString()}`, {}, signal);
  },

  async listMatching(signal?: AbortSignal): Promise<BloodRequest[]> {
    return api.get<BloodRequest[]>("/donors/me/matching-requests", signal);
  },

  async respondToMatch(
    bloodRequestPublicId: string,
    action: "ACCEPT" | "REJECT",
    signal?: AbortSignal
  ): Promise<{ status: string; blood_request_public_id: string }> {
    return api.post(
      `/donors/me/matching-requests/${bloodRequestPublicId}/respond`,
      { action },
      signal
    );
  },

  /** Donor volunteers for a matching blood request (creates an accepted connection). */
  async offerToDonate(bloodRequestPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    const params = new URLSearchParams({ blood_request_public_id: bloodRequestPublicId });
    return api.post<DonorRequest>(`/donor-requests/offer?${params.toString()}`, {}, signal);
  },

  async listIncoming(signal?: AbortSignal): Promise<DonorRequest[]> {
    return api.get<DonorRequest[]>("/donor-requests/incoming", signal);
  },

  async listAccepted(signal?: AbortSignal): Promise<DonorRequest[]> {
    return api.get<DonorRequest[]>("/donor-requests/accepted", signal);
  },

  async listConnections(signal?: AbortSignal): Promise<DonorRequest[]> {
    return api.get<DonorRequest[]>("/donor-requests/connections", signal);
  },

  async acceptRequest(donorRequestPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    return api.patch<DonorRequest>(`/donor-requests/${donorRequestPublicId}/accept`, {}, signal);
  },

  async rejectRequest(donorRequestPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    return api.patch<DonorRequest>(`/donor-requests/${donorRequestPublicId}/reject`, {}, signal);
  },

  async withdrawRequest(donorRequestPublicId: string, signal?: AbortSignal): Promise<{ message: string }> {
    return api.delete<{ message: string }>(`/donor-requests/${donorRequestPublicId}`, signal);
  },
};
