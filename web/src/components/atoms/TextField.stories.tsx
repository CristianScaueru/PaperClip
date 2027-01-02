import type {Meta, StoryObj} from '@storybook/react-vite';
import {TextField} from './TextField';

// Label and single-line input as siblings.
const meta = {title: 'Atoms/TextField', component: TextField, args: {id: 'story-title', label: 'Title'}} satisfies Meta<typeof TextField>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Empty: Story = {};
export const WithValue: Story = {args: {defaultValue: 'Weekly plan'}};
export const Disabled: Story = {args: {disabled: true, defaultValue: 'Weekly plan'}};
