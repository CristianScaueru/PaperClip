import type {FormEvent} from 'react';
import {Button} from '../atoms/Button';
import {FieldLabel, TextInput} from '../atoms/TextField';

// The label stays outside the row that holds the input and buttons, as it always did.
export function SearchForm({query, ready, showTools, onQueryChange, onSubmit, onClear}: {
  query: string; ready: boolean; showTools: boolean; onQueryChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void; onClear: () => void;
}) {
  return <form className="search" onSubmit={onSubmit}>
    <FieldLabel htmlFor="search">Search all notes</FieldLabel>
    <div>
      <TextInput id="search" value={query} onChange={e => onQueryChange(e.target.value)} placeholder="Find a thought…" disabled={!ready}/>
      <Button type="submit" disabled={!ready}>Search</Button>
      {showTools && <>
        <Button type="button" onClick={() => {const box = document.getElementById('search') as HTMLInputElement; box.focus(); box.select();}}>Edit search</Button>
        <Button type="button" onClick={onClear}>Clear search</Button>
      </>}
    </div>
  </form>;
}
