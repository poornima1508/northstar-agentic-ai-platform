
import keycloak from './keycloak'

let initializationPromise: Promise<boolean> | null = null

export function initializeAuth(): Promise<boolean> {
  if (!initializationPromise) {
    initializationPromise = keycloak.init({
      onLoad: 'check-sso',
      pkceMethod: 'S256',
      checkLoginIframe: false,
    })
  }

  return initializationPromise
}
