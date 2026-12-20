const bcrypt = require('bcryptjs');

const adminUser = process.env.NODERED_USER || "admin";
const adminPass = process.env.NODERED_PASSWORD || "";

module.exports = {
    flowFile: 'flows.json',
    uiPort: process.env.PORT || 1880,
    credentialSecret: process.env.NODERED_CREDENTIAL_SECRET || "",

    // Authentification pour l'editeur Node-RED (http://localhost:1880)
    adminAuth: {
        type: "credentials",
        users: [{
            username: adminUser,
            password: bcrypt.hashSync(adminPass, 8),
            permissions: "*"
        }]
    },

    // Authentification pour Dashboard 2.0 (http://localhost:1880/dashboard)
    dashboard: {
        middleware: function (req, res, next) {
            const auth = req.headers.authorization;
            if (!auth || !auth.startsWith('Basic ')) {
                res.set('WWW-Authenticate', 'Basic realm="Smart Environment Dashboard"');
                return res.status(401).send('Authentification requise');
            }
            const [user, pass] = Buffer.from(auth.split(' ')[1], 'base64').toString().split(':');
            if (user === adminUser && pass === adminPass) {
                return next();
            }
            res.set('WWW-Authenticate', 'Basic realm="Smart Environment Dashboard"');
            return res.status(401).send('Identifiants invalides');
        }
    }
};
