param location string = resourceGroup().location
param containerAppName string = 'smart-grid-gateway'
param managedEnvName string
param containerImage string

@description('Fully qualified ACR login server, e.g. myregistry.azurecr.io')
param containerRegistryServer string

@description('ACR username (or service principal appId) that can pull the image.')
param containerRegistryUsername string

@secure()
@description('Password or access token that matches the ACR username.')
param containerRegistryPassword string

@description('Base URL of the Smart Grid Monitor REST API.')
param appUrl string

@description('Hostname of the MQTT broker.')
param mqttBroker string = 'test.mosquitto.org'

@description('Port of the MQTT broker.')
param mqttPort int = 1883

@secure()
@description('JSON map of MQTT device ids to REST API keys.')
param deviceApiKeys string

@description('Minimum instances kept warm.')
param minReplicas int = 1

@description('Maximum instances allowed to scale out.')
param maxReplicas int = 1

resource managedEnv 'Microsoft.App/managedEnvironments@2024-03-01' existing = {
  name: managedEnvName
}

resource containerApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: containerAppName
  location: location
  properties: {
    managedEnvironmentId: managedEnv.id
    configuration: {
      secrets: [
        {
          name: 'device-api-keys'
          value: deviceApiKeys
        }
        {
          name: 'acr-password'
          value: containerRegistryPassword
        }
      ]
      registries: [
        {
          server: containerRegistryServer
          username: containerRegistryUsername
          passwordSecretRef: 'acr-password'
        }
      ]
      ingress: {
        external: true
        targetPort: 8000
        transport: 'auto'
      }
    }
    template: {
      revisionSuffix: 'v1'
      containers: [
        {
          name: 'gateway'
          image: containerImage
          env: [
            {
              name: 'APP_URL'
              value: appUrl
            }
            {
              name: 'MQTT_BROKER'
              value: mqttBroker
            }
            {
              name: 'MQTT_PORT'
              value: string(mqttPort)
            }
            {
              name: 'DEVICE_API_KEYS'
              secretRef: 'device-api-keys'
            }
            {
              name: 'PORT'
              value: '8000'
            }
          ]
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/'
                port: 8000
              }
              initialDelaySeconds: 10
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/'
                port: 8000
              }
              initialDelaySeconds: 5
              periodSeconds: 30
            }
          ]
          resources: {
            cpu: 0.5
            memory: '1Gi'
          }
        }
      ]
      scale: {
        minReplicas: minReplicas
        maxReplicas: maxReplicas
      }
    }
  }
}
