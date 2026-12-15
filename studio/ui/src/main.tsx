import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { setBackend } from './api';
import './index.css';

async function start() {
  if (import.meta.env.VITE_DEMO) {
    const { demoBackend } = await import('./demo');
    setBackend(await demoBackend());
  }
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}

start();
