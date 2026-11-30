
import Keycloak from 'keycloak-js'

const keycloakUrl =
  import.meta.env.VITE_KEYCLOAK_URL ||
  'http://127.0.0.1:8081'

const keycloak = new Keycloak({
  url: keycloakUrl,
  realm: 'northstar-finance',
  clientId: 'northstar-finance-api',
})

export default keycloak
