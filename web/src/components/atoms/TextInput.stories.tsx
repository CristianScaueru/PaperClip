import type {Meta, StoryObj} from '@storybook/react-vite';
import {TextInput} from './TextField';

// Bare single-line input, for layouts where the label is placed separately with FieldLabel.
const meta = {title: 'Atoms/TextInput', component: TextInput, args: {id: 'story-input', 'aria-label': 'Search notes', placeholder: 'Search'}} satisfies Meta<typeof TextInput>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Disabled: Story = {args: {disabled: true}};
