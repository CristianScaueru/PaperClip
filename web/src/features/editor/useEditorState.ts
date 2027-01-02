import {useEffect, useRef, useState} from 'react';
import type {Editor} from '../../editor';

// Editor and note-opening state. Refs mirror the latest values for async code; epochs drop stale note loads.
export function useEditorState() {
  const [editor, reactSetEditor] = useState<Editor>();
  const editorRef = useRef<Editor | undefined>(undefined);
  const setEditor = (value: Editor | undefined) => {editorRef.current = value; reactSetEditor(value);};
  const [loadingNote, setLoadingNote] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [retryLoad, setRetryLoad] = useState<(() => void)>();
  const [tab, setTab] = useState('edit');
  const loadingEpoch = useRef(0);
  const titleRef = useRef<HTMLInputElement>(null);
  const focusTitle = useRef(false);
  const errorRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (editor && focusTitle.current) {focusTitle.current = false; titleRef.current?.focus();}
  }, [editor]);
  useEffect(() => {if (loadError) errorRef.current?.focus();}, [loadError]);
  return {editor, editorRef, setEditor, loadingNote, setLoadingNote, loadError, setLoadError, retryLoad, setRetryLoad,
    tab, setTab, loadingEpoch, titleRef, focusTitle, errorRef};
}
