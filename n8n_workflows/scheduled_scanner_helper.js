function getMonitoredRepositories(envString) {
    if (!envString) {
        return [];
    }
    return envString
        .split(',')
        .map(r => r.trim())
        .filter(Boolean);
}

function shouldTriggerNotification(report) {
    if (!report || !report.summary) {
        return false;
    }
    const criticalCount = report.summary.critical_count || 0;
    const highCount = report.summary.high_count || 0;
    return criticalCount > 0 || highCount > 0;
}

module.exports = {
    getMonitoredRepositories,
    shouldTriggerNotification
};
