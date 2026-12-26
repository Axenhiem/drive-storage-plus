// Local Qt GUI plug-in for Folio. Watch the sidebar and folder menus of Files windows.
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QProcess>
#include <QGenericPlugin>
#include <QGuiApplication>
#include <QQmlComponent>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQuickWindow>
#include <QQuickItem>
#include <QTimer>
#include "foldermeter.h"

// Read the current widget setting when the System menu opens. Omarchy's CLI
// applies edits so that widget order and unrelated settings stay intact.
class BarIconControl : public QObject {
    Q_OBJECT
    const QString id = QStringLiteral("axenhiem.drive-storage-plus");
public:
    using QObject::QObject;
    Q_INVOKABLE QString state() const {
        const auto base = QDir::homePath() + "/.config/omarchy/";
        if (!QFileInfo::exists(base + "plugins/" + id + "/manifest.json")) return {};
        QFile file(base + "shell.json");
        if (!file.open(QIODevice::ReadOnly)) return {};
        const auto config = QJsonDocument::fromJson(file.readAll());
        if (!config.isObject()) return {};
        const auto layout = config.object().value("bar").toObject().value("layout").toObject();
        for (const auto &section : layout) {
            for (const auto &value : section.toArray()) {
                const auto widget = value.toObject();
                if (widget.value("id").toString() == id) {
                    const auto show = widget.value("showIcon");
                    return show.toVariant().toString() == "false" ? "hidden" : "visible";
                }
            }
        }
        return "removed";
    }

    Q_INVOKABLE void setShown(bool show) const {
        const auto status = state();
        if (status.isEmpty() || (status == "visible") == show) return;
        const auto args = status == "removed"
            ? QStringList{"bar", "put", id, "--section", "right", "--before", "omarchy.monitor"}
            : QStringList{"bar", "set", id, "showIcon", show ? "true" : "false", "--json"};
        if (!QProcess::startDetached("omarchy", args))
            qWarning() << "Could not start the Omarchy bar command";
    }
};

class DriveStoragePlus final : public QGenericPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QGenericPluginFactoryInterface_iid FILE "metadata.json")

    static QQuickItem *sidebar(QQuickItem *item) {
        if (item->metaObject()->indexOfProperty("pluginRows") >= 0 &&
            item->metaObject()->indexOfProperty("pluginsAt") >= 0)
            return item;
        for (auto *child : item->childItems())
            if (auto *found = sidebar(child))
                return found;
        return nullptr;
    }

    static void attach(QWindow *window) {
        auto *view = qobject_cast<QQuickWindow *>(window);
        if (!view || !view->contentItem()) return;
        auto *side = sidebar(view->contentItem());
        if (!side || side->property("_driveStoragePlus").toBool() || !qmlEngine(side)) return;
        // Keep the two extensions independent if Folio changes one of its views.
        auto install = [side](const QString &name, QVariantMap props) {
            QQmlComponent component(qmlEngine(side), QUrl("qrc:/driveplus/" + name));
            props.insert("side", QVariant::fromValue(side));
            if (auto *object = component.createWithInitialProperties(props, qmlContext(side)))
                object->setParent(side);
            else
                qWarning().noquote() << component.errorString();
        };
        install("DriveRow.qml", {{"barIcon", QVariant::fromValue<QObject*>(new BarIconControl(side))}});
        install("FolderMenus.qml", {{"win", QVariant::fromValue(view)}});
        side->setProperty("_driveStoragePlus", true);
    }

public:
    QObject *create(const QString &, const QString &) override {
        qmlRegisterType<FolderMeter>("Local.DrivePlus",1,0,"FolderMeter");
        // Restore the caller's Qt plug-in search path for apps opened from Files.
        if (qEnvironmentVariableIsSet("DRIVE_PLUS_DIR")) {
            const auto dir = qgetenv("DRIVE_PLUS_DIR");
            const auto paths = qgetenv("QT_PLUGIN_PATH");
            if (paths == dir) qunsetenv("QT_PLUGIN_PATH");
            else if (paths.startsWith(dir + ':')) qputenv("QT_PLUGIN_PATH", paths.mid(dir.size()+1));
            qunsetenv("DRIVE_PLUS_DIR");
        }
        connect(qGuiApp, &QGuiApplication::focusWindowChanged, this, &DriveStoragePlus::attach);
        QTimer::singleShot(0, this, [] {
            for (auto *window : QGuiApplication::topLevelWindows()) attach(window);
        });
        return new QObject(this);
    }
};
#include "hover.moc"
