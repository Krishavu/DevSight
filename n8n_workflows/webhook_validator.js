const crypto = require('crypto');

function verifyAndExtract(headers, body, secret) {
    const signatureHeader = headers['x-hub-signature-256'] || headers['X-Hub-Signature-256'] || '';
    
    const rawBody = typeof body === 'object' ? JSON.stringify(body) : body;
    
    const hmac = crypto.createHmac('sha256', secret);
    hmac.update(rawBody);
    const expectedSignature = 'sha256=' + hmac.digest('hex');
    
    if (signatureHeader !== expectedSignature) {
        throw new Error('Invalid signature');
    }
    
    const prUrl = body.pull_request?.html_url;
    const repository = body.repository?.full_name;
    const commitSha = body.pull_request?.head?.sha;
    
    if (!prUrl || !repository || !commitSha) {
        throw new Error('Missing required webhook payload fields');
    }
    
    return {
        pr_url: prUrl,
        repository: repository,
        commit_sha: commitSha
    };
}

module.exports = { verifyAndExtract };
