function validatePrUrl(url) {
  if (!url) return false;
  // Match backend pattern: ^https://github\.com/[\w\-]+/[\w\-\.]+/pull/\d+$
  const regex = /^https:\/\/github\.com\/[\w\-]+\/[\w\-\.]+\/pull\/\d+$/;
  return regex.test(url);
}

module.exports = {
  validatePrUrl
};
