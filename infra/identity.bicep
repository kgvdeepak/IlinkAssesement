// This Bicep file creates a user-assigned managed identity for secure resource access
param environmentName string
param location string

var resourcePrefix = 'ilink'

resource userIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${resourcePrefix}-${environmentName}-identity'
  location: location
}

output userIdentityId string = userIdentity.id
