import type {Meta, StoryObj} from '@storybook/react-vite';
import {SelectField} from './SelectField';

const meta = {
  title: 'Atoms/SelectField',
  component: SelectField,
  args: {id: 'story-select', label: 'Folder', defaultValue: 'all', children: [
    <option key="all" value="all">All notes</option>,
    <option key="inbox" value="inbox">Inbox</option>,
  ]},
} satisfies Meta<typeof SelectField>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Disabled: Story = {args: {disabled: true}};
