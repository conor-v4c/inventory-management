import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import './styles/tokens.css'
import App from './App.vue'
import Dashboard from './views/Dashboard.vue'
import Inventory from './views/Inventory.vue'
import Orders from './views/Orders.vue'
import Demand from './views/Demand.vue'
import Spending from './views/Spending.vue'
import Reports from './views/Reports.vue'
import Restocking from './views/Restocking.vue'

const router = createRouter({
  history: createWebHistory(),
  // meta.showFilters: App.vue renders the global FilterBar only on views that consume useFilters
  routes: [
    { path: '/', component: Dashboard, meta: { showFilters: true } },
    { path: '/inventory', component: Inventory, meta: { showFilters: true } },
    { path: '/orders', component: Orders, meta: { showFilters: true } },
    { path: '/demand', component: Demand, meta: { showFilters: true } },
    { path: '/restocking', component: Restocking },
    { path: '/spending', component: Spending, meta: { showFilters: true } },
    { path: '/reports', component: Reports }
  ]
})

const app = createApp(App)
app.use(router)
app.mount('#app')
