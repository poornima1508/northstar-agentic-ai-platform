
import Keycloak from 'keycloak-js'

const keycloak = new Keycloak({
  url: 'http://127.0.0.1:8081',
  realm: 'northstar-finance',
  clientId: 'northstar-finance-api',
})

export default keycloak
