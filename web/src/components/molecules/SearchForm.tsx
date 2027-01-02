import type {FormEvent} from 'react';

export function SearchForm({query, ready, showTools, onQueryChange, onSubmit, onClear}: {
  query: string; ready: boolean; showTools: boolean; onQueryChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void; onClear: () => void;
}) {
  return <form className="search" onSubmit={onSubmit}><label htmlFor="search">Search all notes</label><div><input id="search" value={query} onChange={e => onQueryChange(e.target.value)} placeholder="Find a thought…" disabled={!ready}/><button type="submit" disabled={!ready}>Search</button>{showTools && <><button type="button" onClick={() => {const box = document.getElementById('search') as HTMLInputElement; box.focus(); box.select();}}>Edit search</button><button type="button" onClick={onClear}>Clear search</button></>}</div></form>;
}
