import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthProvider'
import { AppShell } from './layout/AppShell'
import { ModulePlaceholderPage } from '../features/ModulePlaceholderPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
})

export function App() {
  return (
    <AuthProvider>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AppShell>
            <Routes>
              <Route
                path="/"
                element={
                  <ModulePlaceholderPage
                    title="Platform Overview"
                    serviceName="api-gateway"
                    endpoint="/api/v1/*"
                    description="NEXUS ORIGIN frontend workspace wired for Microsoft Entra ID OIDC and eight bounded microservices."
                  />
                }
              />
              <Route
                path="/suppliers"
                element={
                  <ModulePlaceholderPage
                    title="Supplier Management"
                    serviceName="supplier-service"
                    endpoint="/api/v1/suppliers"
                    description="Supplier onboarding, KYB compliance profiles, facilities, and scorecards."
                  />
                }
              />
              <Route
                path="/procurement"
                element={
                  <ModulePlaceholderPage
                    title="Procurement"
                    serviceName="procurement-service"
                    endpoint="/api/v1/procurement"
                    description="Purchase requisitions, RFQs, supplier quotes, and purchase orders."
                  />
                }
              />
              <Route
                path="/documents"
                element={
                  <ModulePlaceholderPage
                    title="Document Intelligence"
                    serviceName="document-service"
                    endpoint="/api/v1/documents"
                    description="Blob storage upload orchestration, OCR extraction jobs, and tamper-evidence hashes."
                  />
                }
              />
              <Route
                path="/shipments"
                element={
                  <ModulePlaceholderPage
                    title="Shipment Tracking"
                    serviceName="shipment-service"
                    endpoint="/api/v1/shipments"
                    description="Multi-modal shipments, carrier milestones, and chain-of-custody checkpoints."
                  />
                }
              />
              <Route
                path="/inventory"
                element={
                  <ModulePlaceholderPage
                    title="Inventory"
                    serviceName="inventory-service"
                    endpoint="/api/v1/inventory"
                    description="Warehouses, SKUs, stock balances, lots, and reorder triggers."
                  />
                }
              />
              <Route
                path="/risk"
                element={
                  <ModulePlaceholderPage
                    title="Risk Management"
                    serviceName="risk-service"
                    endpoint="/api/v1/risk"
                    description="Continuous supplier and route risk scoring, disruption alerts, and mitigations."
                  />
                }
              />
              <Route
                path="/ai-copilot"
                element={
                  <ModulePlaceholderPage
                    title="AI Orchestration Copilot"
                    serviceName="ai-orchestration-service"
                    endpoint="/api/v1/ai"
                    description="Agentic supply chain recommendations and human-in-the-loop workflow proposals."
                  />
                }
              />
              <Route
                path="/identity"
                element={
                  <ModulePlaceholderPage
                    title="Identity & RBAC"
                    serviceName="identity-service"
                    endpoint="/api/v1/identity"
                    description="Entra ID subject mapping, tenant memberships, roles, and permissions."
                  />
                }
              />
            </Routes>
          </AppShell>
        </BrowserRouter>
      </QueryClientProvider>
    </AuthProvider>
  )
}
