import js from '@eslint/js';
import hooks from 'eslint-plugin-react-hooks';
import globals from 'globals';

// Marks components used in JSX as used, without needing another plugin.
const jsxUses = {
  rules: {
    uses: {
      create: (ctx) => ({
        JSXOpeningElement(node) {
          let n = node.name;
          while (n.type === 'JSXMemberExpression') n = n.object;
          if (n.type === 'JSXIdentifier') ctx.sourceCode.markVariableAsUsed(n.name, node);
        },
      }),
    },
  },
};

export default [
  { ignores: ['dist'] },
  js.configs.recommended,
  {
    files: ['**/*.{js,jsx}'],
    languageOptions: { globals: { ...globals.browser }, parserOptions: { ecmaFeatures: { jsx: true } } },
    plugins: { 'react-hooks': hooks, jsx: jsxUses },
    rules: { 'jsx/uses': 'error', 'react-hooks/rules-of-hooks': 'error', 'react-hooks/exhaustive-deps': 'warn' },
  },
  { files: ['tests/**', '*.config.js'], languageOptions: { globals: globals.node } },
];
