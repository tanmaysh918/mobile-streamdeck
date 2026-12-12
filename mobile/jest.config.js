module.exports = {
  testEnvironment: 'node',
  transform: {
    '^.+\\.[tj]sx?$': 'babel-jest',
  },
  transformIgnorePatterns: [
    'node_modules/(?!(zustand|@expo|expo)/)',
  ],
  testMatch: ['**/__tests__/**/*.test.ts?(x)'],
};
