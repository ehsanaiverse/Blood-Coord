import { api } from "@/lib/api";
import type { BloodRequest, BloodRequestCreate, DonorRequest } from "@/types";

export interface DonorInfo {
  public_id: string;
  name: string;
  blood_group: string;
  address: string;
  eligible_status: boolean;
  available_to_donate: boolean;
}

export interface AvailableDonorsResponse {
  exact_match: DonorInfo[];
  compatible: DonorInfo[];
  request_blood_type: string;
}

export const requestsApi = {
  async create(data: BloodRequestCreate, signal?: AbortSignal): Promise<BloodRequest> {
    return api.post<BloodRequest>("/requests", data, undefined, signal);
  },

  async listMine(signal?: AbortSignal): Promise<BloodRequest[]> {
    return api.get<BloodRequest[]>("/requests/me", undefined, signal);
  },

  async getAvailableDonors(requestPublicId: string, signal?: AbortSignal): Promise<AvailableDonorsResponse> {
    return api.get<AvailableDonorsResponse>(`/requests/${requestPublicId}/available-donors`, undefined, signal);
  },

  async notifyDonors(requestPublicId: string, donorPublicIds: string[], signal?: AbortSignal): Promise<{ notified: number }> {
    return api.post<{ notified: number }>(
      `/requests/${requestPublicId}/notify-donors`,
      { donor_public_ids: donorPublicIds },
      undefined,
      signal
    );
  },

  async sendRequest(bloodRequestPublicId: string, donorPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    const params = new URLSearchParams({
      blood_request_public_id: bloodRequestPublicId,
      donor_public_id: donorPublicId,
    });
    return api.post<DonorRequest>(`/donor-requests?${params.toString()}`, {}, undefined, signal);
  },

  /** Donor volunteers for a matching blood request (creates an accepted connection). */
  async offerToDonate(bloodRequestPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    const params = new URLSearchParams({ blood_request_public_id: bloodRequestPublicId });
    return api.post<DonorRequest>(`/donor-requests/offer?${params.toString()}`, {}, undefined, signal);
  },

  async listIncoming(signal?: AbortSignal): Promise<DonorRequest[]> {
    return api.get<DonorRequest[]>("/donor-requests/incoming", undefined, signal);
  },

  async listAccepted(signal?: AbortSignal): Promise<DonorRequest[]> {
    return api.get<DonorRequest[]>("/donor-requests/accepted", undefined, signal);
  },

  async listConnections(signal?: AbortSignal): Promise<DonorRequest[]> {
    return api.get<DonorRequest[]>("/donor-requests/connections", undefined, signal);
  },

  async acceptRequest(donorRequestPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    return api.patch<DonorRequest>(`/donor-requests/${donorRequestPublicId}/accept`, {}, undefined, signal);
  },

  async rejectRequest(donorRequestPublicId: string, signal?: AbortSignal): Promise<DonorRequest> {
    return api.patch<DonorRequest>(`/donor-requests/${donorRequestPublicId}/reject`, {}, undefined, signal);
  },
};
