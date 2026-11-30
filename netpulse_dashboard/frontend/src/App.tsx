import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { getHealth } from './api/health'
import { getDevices, registerDevice, type Device } from './api/devices'
import './App.css'

function App() {
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [devices, setDevices] = useState<Device[] | null>(null)
  const [devicesError, setDevicesError] = useState<string | null>(null)
  const [name, setName] = useState('')
  const [ipAddress, setIpAddress] = useState('')
  const [registering, setRegistering] = useState(false)
  const [registrationError, setRegistrationError] = useState<string | null>(null)
  const requestId = useRef(0)

  const refreshDevices = useCallback(async (signal?: AbortSignal) => {
    const id = ++requestId.current
    try {
      const result = await getDevices(signal)
      if (id === requestId.current && !signal?.aborted) {
        setDevices(result)
        setDevicesError(null)
      }
    } catch (requestError: unknown) {
      if (id === requestId.current && !signal?.aborted) {
        setDevicesError(
          requestError instanceof Error ? requestError.message : 'Unable to load devices.',
        )
      }
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const counter = requestId
    void Promise.resolve().then(() => {
      if (!controller.signal.aborted) {
        return refreshDevices(controller.signal)
      }
    })
    const interval = setInterval(() => void refreshDevices(controller.signal), 10000)
    return () => {
      controller.abort()
      clearInterval(interval)
      counter.current++
    }
  }, [refreshDevices])

  async function handleRegister(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!name.trim() || !ipAddress.trim()) {
      setRegistrationError('Enter a device name and IP address.')
      return
    }
    setRegistering(true)
    setRegistrationError(null)
    try {
      await registerDevice({ name: name.trim(), ip_address: ipAddress.trim() })
      setName('')
      setIpAddress('')
      await refreshDevices()
    } catch (requestError: unknown) {
      setRegistrationError(
        requestError instanceof Error ? requestError.message : 'Unable to register device.',
      )
    } finally {
      setRegistering(false)
    }
  }

  useEffect(() => {
    let active = true
    let controller: AbortController
    let nextCheck: ReturnType<typeof setTimeout>

    async function checkHealth() {
      controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), 10000)

      try {
        await getHealth(controller.signal)
        if (active) {
          setError(null)
        }
      } catch (requestError: unknown) {
        if (active) {
          setError(
            controller.signal.aborted
              ? 'The health check timed out.'
              : requestError instanceof Error
                ? requestError.message
                : 'Unable to reach the backend.',
          )
        }
      } finally {
        clearTimeout(timeout)
        if (active) {
          setLoading(false)
          nextCheck = setTimeout(checkHealth, 30000)
        }
      }
    }

    void checkHealth()

    return () => {
      active = false
      controller.abort()
      clearTimeout(nextCheck)
    }
  }, [])

  return (
    <main className="app">
      <header className="app-header">
        <p className="eyebrow">Full-stack starter</p>
        <h1>NetPulse</h1>
        <p className="intro">
          React and Vite frontend connected to a FastAPI backend.
        </p>
      </header>

      <section className="status-card" aria-live="polite">
        <div>
          <h2>Backend status</h2>
          <p>
            {loading && 'Checking the API…'}
            {!loading && !error && 'API online'}
            {!loading && error && `API offline: ${error}`}
          </p>
        </div>
        <span
          className={`status-indicator ${loading ? 'is-loading' : error ? 'is-error' : 'is-online'}`}
          role="status"
          aria-label={loading ? 'Checking backend' : error ? 'Backend unavailable' : 'Backend online'}
        />
      </section>

      <section className="devices-card" aria-labelledby="devices-heading">
        <h2 id="devices-heading">Network devices registered</h2>
        <div aria-live="polite">
          {devicesError ? (
            <p className="form-error">Unable to load devices: {devicesError}</p>
          ) : devices === null ? (
            <p className="devices-note">Loading devices…</p>
          ) : (
            <>
              <p className="device-count">{devices.length}</p>
              <p className="devices-note">Registered devices, refreshed every 10 seconds.</p>
              {devices.length > 0 && (
                <ul className="device-list">
                  {devices.map((device) => (
                    <li key={device.id}>
                      <strong>{device.name}</strong> <span>{device.ip_address}</span>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
        <form className="device-form" onSubmit={handleRegister}>
          <h3>Register a device</h3>
          <label htmlFor="device-name">Device name</label>
          <input
            id="device-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={100}
            required
          />
          <label htmlFor="device-ip">IP address</label>
          <input
            id="device-ip"
            value={ipAddress}
            onChange={(event) => setIpAddress(event.target.value)}
            placeholder="192.168.1.1"
            required
          />
          {registrationError && <p className="form-error" role="alert">{registrationError}</p>}
          <button type="submit" disabled={registering}>
            {registering ? 'Registering…' : 'Register device'}
          </button>
        </form>
      </section>
    </main>
  )
}

export default App
