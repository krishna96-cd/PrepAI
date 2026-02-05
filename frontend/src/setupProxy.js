const { createProxyMiddleware } = require('http-proxy-middleware');

module.exports = function(app) {
  app.use(
    '/api',
    createProxyMiddleware({
      target: 'http://localhost:8000',
      changeOrigin: true,
    })
  );
  
  // Handle favicon requests locally to avoid proxy errors
  app.use('/favicon.ico', (req, res) => {
    res.status(204).end(); // No content response
  });
};

