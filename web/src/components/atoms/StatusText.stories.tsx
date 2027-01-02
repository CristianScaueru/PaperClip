import type {Meta, StoryObj} from '@storybook/react-vite';
import {StatusText} from './StatusText';

const meta = {title: 'Atoms/StatusText', component: StatusText, args: {children: 'Saved'}} satisfies Meta<typeof StatusText>;
export default meta;
type Story = StoryObj<typeof meta>;

// Plain status text, announced only when its content changes and politeness is not requested.
export const Default: Story = {};
// Status text announced politely as a paragraph, as the editor status is.
export const Polite: Story = {args: {as: 'p', polite: true, children: 'Unsaved changes'}};
