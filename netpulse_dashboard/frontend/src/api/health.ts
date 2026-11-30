import { apiGet } from './client'

export interface HealthResponse {
  status: 'ok'
}

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await apiGet<unknown>('/health', signal)

  if (
    typeof response !== 'object' ||
    response === null ||
    !('status' in response) ||
    response.status !== 'ok'
  ) {
    throw new Error('The API returned an unexpected health status.')
  }

  return { status: 'ok' }
}
