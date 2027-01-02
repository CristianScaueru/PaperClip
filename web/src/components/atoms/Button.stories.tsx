import type {Meta, StoryObj} from '@storybook/react-vite';
import {fn} from 'storybook/test';
import {Button} from './Button';

const meta = {title: 'Atoms/Button', component: Button, args: {children: 'Save', onClick: fn()}} satisfies Meta<typeof Button>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Idle: Story = {};
export const Primary: Story = {args: {className: 'primary'}};
export const Disabled: Story = {args: {disabled: true, children: 'Working…'}};
