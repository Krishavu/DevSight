function getActiveChannels(config) {
    const channels = [];
    if (!config) return channels;
    if (config.GITHUB_TOKEN) {
        channels.push('github');
    }
    if (config.SLACK_WEBHOOK_URL) {
        channels.push('slack');
    }
    if (config.SENDGRID_API_KEY) {
        channels.push('email');
    }
    if (config.GOOGLE_SHEETS_ID) {
        channels.push('google_sheets');
    }
    return channels;
}

function hasBotIdentifier(comment) {
    if (!comment) return false;
    return comment.includes('DevSight Bot') || comment.includes('DevSight AI Code Review Bot');
}

function processReportDelivery(report, config) {
    const results = {
        github: null,
        slack: null,
        email: null,
        google_sheets: null,
        errors: []
    };

    if (!config) return results;

    // 1. GitHub Comment Posting
    if (config.GITHUB_TOKEN) {
        try {
            if (config.GITHUB_FAIL === true) {
                throw new Error("GitHub API failed");
            }
            const comment = report.github_comment || '';
            if (!hasBotIdentifier(comment)) {
                throw new Error("Missing bot identifier in GitHub comment");
            }
            results.github = { success: true, comment: comment };
        } catch (e) {
            results.errors.push({ channel: 'github', error: e.message });
        }
    }

    // 2. Slack Block Kit posting
    if (config.SLACK_WEBHOOK_URL) {
        try {
            if (config.SLACK_FAIL === true) {
                throw new Error("Slack API failed");
            }
            results.slack = { success: true, payload: report.slack_blocks };
        } catch (e) {
            results.errors.push({ channel: 'slack', error: e.message });
        }
    }

    // 3. SendGrid Email sending
    if (config.SENDGRID_API_KEY) {
        try {
            if (config.EMAIL_FAIL === true) {
                throw new Error("SendGrid API failed");
            }
            results.email = { success: true, html: report.html_email };
        } catch (e) {
            results.errors.push({ channel: 'email', error: e.message });
        }
    }

    // 4. Google Sheets append
    if (config.GOOGLE_SHEETS_ID) {
        try {
            if (config.SHEETS_FAIL === true) {
                throw new Error("Google Sheets API failed");
            }
            results.google_sheets = {
                success: true,
                row: [
                    report.metadata?.repository || "unknown/unknown",
                    report.report?.summary?.overall_score ?? report.summary?.overall_score ?? 100,
                    report.metadata?.created_at || new Date().toISOString()
                ]
            };
        } catch (e) {
            results.errors.push({ channel: 'google_sheets', error: e.message });
        }
    }

    return results;
}

module.exports = {
    getActiveChannels,
    hasBotIdentifier,
    processReportDelivery
};
