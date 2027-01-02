import {definePreview} from '@storybook/react-vite';
// The same stylesheet the app loads, so every entry is shown with the real look (feature 5 tokens).
import '../src/style.css';

export default definePreview({
  parameters: {
    layout: 'padded',
    controls: {expanded: true},
  },
});
