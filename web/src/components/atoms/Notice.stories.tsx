import type {Meta, StoryObj} from '@storybook/react-vite';
import {fn} from 'storybook/test';
import {Notice} from './Notice';

const meta = {title: 'Atoms/Notice', component: Notice, args: {message: 'Note saved.', onDismiss: fn()}} satisfies Meta<typeof Notice>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Message: Story = {};
export const LongMessage: Story = {args: {message: 'The note was saved on the server, but the folder list could not be refreshed. Reload the page to see the latest folders.'}};
