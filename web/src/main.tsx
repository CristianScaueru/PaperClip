import {createRoot} from 'react-dom/client';
import {App} from './App';
import {NoteView} from './NoteView';
import './tokens.css';
import './style.css';
import './view.css';

// /notes/{id}/view is the chrome-free read-only page; every other address opens the editor application.
const view = /^\/notes\/([a-zA-Z0-9_-]+)\/view$/.exec(location.pathname);
createRoot(document.getElementById('root')!).render(view ? <NoteView id={view[1]}/> : <App/>);
