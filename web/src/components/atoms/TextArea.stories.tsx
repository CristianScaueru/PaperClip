import type {Meta, StoryObj} from '@storybook/react-vite';
import {TextArea} from './TextField';

// Label and multi-line text area.
const meta = {title: 'Atoms/TextArea', component: TextArea, args: {id: 'story-body', label: 'Note body', defaultValue: 'First line\nSecond line', rows: 4}} satisfies Meta<typeof TextArea>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Disabled: Story = {args: {disabled: true}};
