// src/router/index.ts
import {createRouter, createWebHistory} from 'vue-router'
import TerminalView from '../views/TerminalView.vue'

const router = createRouter({
    history: createWebHistory(),
    routes: [
        {path: '/', component: TerminalView},
        {path: '/terminal', component: TerminalView}
    ]
})

export default router