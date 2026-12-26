// Test-only Qt driver built in a disposable directory. Never used in a real window.
#include <QFile>
#include <QGenericPlugin>
#include <QGuiApplication>
#include <QQuickItem>
#include <QPointer>
#include <QQuickWindow>
#include <QTimer>
#include <QSet>
#include <QQmlEngine>
#include <QtTest/QTest>

class StorageVerify : public QGenericPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QGenericPluginFactoryInterface_iid FILE "verify.json")
    QPoint folder, bar, rootAction, otherDrive;
    bool track = false, fill = false, tooltip = false, icon = false, folderBar = false;
    QString measured;
    QPointer<QQuickItem> systemCaption, systemMeter;
    bool updatedTooltip = false;
    QSet<QString> devices, names;
    bool portable = false;
    void check(QQuickItem *item) {
        if (!item->isVisible()) return;
        if (item->objectName() == "driveTrack") track = true;
        if (item->objectName() == "hardDriveIcon") {
            icon = item->width() > 0;
            if (item->property("external").toBool()) portable = true;
        }
        if (item->objectName() == "folderFill") folderBar = item->width() > 0;
        if (item->objectName() == "driveFill") fill = true;
        const auto pt = item->mapToScene(QPointF(4,item->height()/2)).toPoint();
        const auto text = item->property("text").toString();
        if (item->objectName() == "driveDevice") devices.insert(text);
        if (item->objectName() == "driveLabel") names.insert(text);
        if (item->objectName() == "openFilesystemRoot") rootAction = pt + QPoint(38,0);
        if (item->objectName() == "driveLabel" && text == "Games") otherDrive = pt;
        if (text == "MeasureThisFolder") folder = pt;
        if (item->objectName() == "driveCaption" && text == "89% · 100 GB Free") {
            bar = pt + QPoint(50,-18);
            systemCaption = item;
            for (auto *part : item->parentItem()->childItems())
                if (part->objectName() == "driveTrack") systemMeter = part;
        }
        if (text == "810 of 900 GB used") updatedTooltip = true;
        if (text == "800 of 900 GB used") tooltip = true;
        if (item->objectName() == "folderSizeHeader" &&
            item->property("path").toString().endsWith("/MeasureThisFolder") &&
            item->property("amount").toString().endsWith("MB")) measured = item->property("amount").toString();
        for (auto *child : item->childItems()) check(child);
    }
    static QString currentPath(QQuickWindow *view) {
        auto pane = view->property("activePane").value<QObject*>();
        auto backend = pane ? pane->property("paneBackend").value<QObject*>() : nullptr;
        return backend ? backend->property("path").toString() : QString();
    }

    bool refresh(QQuickWindow *view) {
        if (!systemCaption || !systemMeter) return false;
        const auto caption = systemCaption;
        const auto meter = systemMeter;
        const auto oldFraction = meter->property("fraction").toDouble();
        QTest::keyClick(view, Qt::Key_F5);
        if (!QTest::qWaitFor([&] {
            return caption && meter && caption->property("text").toString() == "90% · 90 GB Free"
                && meter->property("fraction").toDouble() > oldFraction;
        }, 1600)) {
            qWarning() << "System meter was recreated or failed to refresh in place";
            return false;
        }
        QTest::mouseMove(view, bar);
        return QTest::qWaitFor([&] {
            check(view->contentItem());
            return updatedTooltip;
        }, 1300);
    }

    bool navigation(QQuickWindow *view) {
        const QString home = qEnvironmentVariable("HOME");
        auto expect = [view](const QString &path) {
            const bool ok = QTest::qWaitFor([&] { return currentPath(view) == path; }, 900);
            if (!ok) qWarning() << "Unexpected Files destination" << currentPath(view) << "expected" << path;
            return ok;
        };
        auto click = [view](QPoint pos, Qt::MouseButton button = Qt::LeftButton) {
            QTest::mouseMove(view, pos);
            QTest::mouseClick(view, button, Qt::NoModifier, pos);
        };
        QTest::keyClick(view, Qt::Key_Escape);
        QTest::qWait(150);
        click(bar);
        if (!expect(home)) return false;
        QTest::qWait(150);
        click(bar, Qt::RightButton);
        QTest::qWait(180);
        check(view->contentItem());
        if (rootAction.isNull() || currentPath(view) != home) {
            qWarning() << "Missing System context menu or premature navigation";
            return false;
        }
        click(rootAction);
        if (!expect("/")) return false;
        QTest::qWait(150);
        click(otherDrive);
        return expect(home + "/test");
    }
public:
    QObject *create(const QString &,const QString &) override {
        if (QGuiApplication::platformName() != "offscreen") return nullptr;
        auto *poll = new QTimer(this);
        connect(poll, &QTimer::timeout, this, [this,poll] {
            for (auto *w : QGuiApplication::topLevelWindows()) {
                auto *view = qobject_cast<QQuickWindow *>(w);
                if (!view || !view->isVisible()) continue;
                check(view->contentItem());
                if (folder.isNull() || bar.isNull() || !portable || devices.size() != 6
                    || !devices.contains("sdb1") || !devices.contains("sdc1") || !names.contains("Backup")
                    || !names.contains("System") || !names.contains("Games")) continue;
                poll->stop();
                QTest::mouseMove(view, bar);
                QTimer::singleShot(1000, view, [this,view] {
                    check(view->contentItem());
                    QTest::mouseMove(view, folder);
                    QTest::mouseClick(view, Qt::RightButton, Qt::NoModifier, folder);
                    QTimer::singleShot(850, view, [this,view] {
                        check(view->contentItem());
                        const QString first = measured;
                        QTest::keyClick(view, Qt::Key_Escape);
                        // Add a second file in the isolated test folder, then reopen the same menu.
                        QTimer::singleShot(250, view, [this,view,first] {
                            const auto dir = qEnvironmentVariable("HOME") + "/test/MeasureThisFolder/";
                            if (!QFile::copy(dir + "payload", dir + "another")) {
                                QCoreApplication::exit(3);
                                return;
                            }
                            // A header created without a QObject owner disappears during GC.
                            qmlEngine(view)->collectGarbage();
                            measured.clear();
                            folderBar = false;
                            QTest::mouseClick(view, Qt::RightButton, Qt::NoModifier, folder);
                            QTimer::singleShot(850, view, [this,view,first] {
                                check(view->contentItem());
                                const auto mb = [](const QString &s) {return s.section(' ',0,0).toDouble();};
                                bool passed = track && fill && icon && folderBar && tooltip && mb(first) > 1.9
                                              && mb(measured) > mb(first) + 1.9;
                                if (passed) passed = navigation(view) && refresh(view);
                                if (passed) {
                                    QFile pass(qEnvironmentVariable("XDG_RUNTIME_DIR") + "/passed");
                                    if (pass.open(QFile::WriteOnly)) pass.write("ok\n");
                                }
                                QCoreApplication::exit(passed ? 0 : 1);
                            });
                        });
                    });
                });
                break;
            }
        });
        poll->start(450);
        QTimer::singleShot(9500, [] {QCoreApplication::exit(2);});
        return new QObject(this);
    }
};
#include "verify.moc"
