import {useEffect, useRef} from 'react';
import type {Meta, StoryObj} from '@storybook/react-vite';
import {fn} from 'storybook/test';
import {Dialog} from './Dialog';
import {Button} from './Button';

// Shows the native <dialog> as a modal, the way the app opens it through its ref.
function OpenDialog({onCancel}: {onCancel: () => void}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { ref.current?.showModal(); }, []);
  return <Dialog ref={ref} labelledBy="story-dialog-title" onCancel={onCancel}>
    <h2 id="story-dialog-title">Rename folder</h2><p>Enter a new name.</p>
    <div className="dialog-actions"><Button onClick={() => ref.current?.close()}>Cancel</Button></div>
  </Dialog>;
}

const meta = {title: 'Atoms/Dialog', component: Dialog, args: {labelledBy: 'story-dialog-title', children: 'Dialog content', onCancel: fn()}} satisfies Meta<typeof Dialog>;
export default meta;
type Story = StoryObj<typeof meta>;

// Closed: the dialog element is in the page but not shown.
export const Closed: Story = {};
// Open: the dialog is shown as a modal with its accessible name from the heading.
export const Open: Story = {render: args => <OpenDialog onCancel={args.onCancel as () => void}/>};
