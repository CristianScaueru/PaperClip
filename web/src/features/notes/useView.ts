import {useRef, useState} from 'react';
import type {View} from './view';

// The current list view, with a ref that async list and history code reads without waiting for a render.
export function useView() {
  const [view, setView] = useState<View>({kind: 'all'});
  const viewRef = useRef(view); viewRef.current = view;
  return {view, setView, viewRef};
}
