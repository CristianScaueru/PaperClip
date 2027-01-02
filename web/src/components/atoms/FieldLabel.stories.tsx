import type {Meta, StoryObj} from '@storybook/react-vite';
import {FieldLabel} from './TextField';

// Label on its own, for layouts that place the label outside the wrapper of its control.
const meta = {title: 'Atoms/FieldLabel', component: FieldLabel, args: {htmlFor: 'story-title', children: 'Title'}} satisfies Meta<typeof FieldLabel>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
