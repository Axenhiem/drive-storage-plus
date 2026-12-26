#pragma once
#include <QProcess>
#include <QTimer>

// One short-lived process per open menu. Only the chosen path is an operand.
// Do not walk symlinks inside it, cross mounts, or keep a stale result.
class FolderMeter : public QObject {
    Q_OBJECT
    Q_PROPERTY(qint64 bytes READ bytes NOTIFY changed)
    Q_PROPERTY(bool partial READ partial NOTIFY changed)
public:
    using QObject::QObject;
    ~FolderMeter() override { stop(); }
    qint64 bytes() const { return total; }
    bool partial() const { return incomplete; }

    Q_INVOKABLE void stop() {
        if (!job) return;
        auto *old = job;
        job = nullptr;
        old->kill(); // Queued results from a prior menu are ignored below.
    }

    Q_INVOKABLE void start(const QString &path) {
        stop();
        total = -1;
        incomplete = false;
        emit changed();
        if (!path.startsWith('/') || path.contains(QChar::Null)) {
            unavailable();
            return;
        }
        auto *p = job = new QProcess;
        p->setStandardErrorFile(QProcess::nullDevice());
        connect(p, &QProcess::finished, p, &QObject::deleteLater);
        connect(p, &QProcess::errorOccurred, p, [p](QProcess::ProcessError e) {
            if (e == QProcess::FailedToStart) p->deleteLater();
        });
        connect(p, &QProcess::errorOccurred, this, [this,p](QProcess::ProcessError) {
            if (job == p) { stop(); unavailable(); }
        });
        connect(p, &QProcess::finished, this, [this,p](int code, QProcess::ExitStatus status) {
            if (job != p) return;
            job = nullptr;
            const QByteArray line = p->readAllStandardOutput();
            const auto tab = line.indexOf('\t');
            bool ok = false;
            const qint64 value = line.left(tab).toLongLong(&ok);
            if (status != QProcess::NormalExit || tab <= 0 || !ok || value < 0) {
                unavailable();
                return;
            }
            total = value;
            incomplete = code != 0;
            emit changed();
        });
        QTimer::singleShot(120000, p, [p]{ p->kill(); });
        p->start("/usr/bin/nice", {"-n", "10", "/usr/bin/du", "-sxH", "-B1", "--", path});
    }
signals:
    void changed();
private:
    void unavailable() { total = -2; emit changed(); }
    QProcess *job = nullptr;
    qint64 total = -1;
    bool incomplete = false;
};
