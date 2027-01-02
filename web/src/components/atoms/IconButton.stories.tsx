import type {Meta, StoryObj} from '@storybook/react-vite';
import {fn} from 'storybook/test';
import {IconButton} from './Button';

// Icon-only button: the accessible name is required, so the symbol is never announced alone.
const meta = {title: 'Atoms/IconButton', component: IconButton, args: {label: 'Dismiss message', children: '×', onClick: fn()}} satisfies Meta<typeof IconButton>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Idle: Story = {};
export const Disabled: Story = {args: {disabled: true}};
