// Component catalogue (LOC-71, slice 2A). Developer tool only: it is run locally with `npm run catalogue`
// or built with `npm run catalogue:build` in CI. It is never part of the production image, because the
// Dockerfile runtime stage copies only api/ and the built web/dist.
import {defineMain} from '@storybook/react-vite/node';

export default defineMain({
  framework: '@storybook/react-vite',
  // Stories sit next to the component they document. Slice 2A covers the atoms; 2B widens this glob.
  stories: ['../src/components/atoms/**/*.stories.@(ts|tsx)'],
});
