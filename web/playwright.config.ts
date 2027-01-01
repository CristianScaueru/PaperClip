import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests', workers:1, use:{baseURL:'http://localhost:8080', headless:true}, reporter:'list', timeout:30000});
