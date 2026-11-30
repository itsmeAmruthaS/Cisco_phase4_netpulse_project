import { apiGet, apiPost } from './client'

export interface Device {
  id: number
  name: string
  ip_address: string
}

export interface NewDevice {
  name: string
  ip_address: string
}

export function getDevices(signal?: AbortSignal): Promise<Device[]> {
  return apiGet<Device[]>('/devices', signal)
}

export function registerDevice(device: NewDevice): Promise<Device> {
  return apiPost<Device>('/devices', device)
}
