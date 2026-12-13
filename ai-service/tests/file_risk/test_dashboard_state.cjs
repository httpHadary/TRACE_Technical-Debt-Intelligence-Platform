// Execute the real dashboard against a tiny DOM/fetch boundary, no browser needed.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

class Element {
    constructor(tag) { this.tag = tag; this.children = []; this.listeners = {}; this.value = ''; this.textContent = ''; }
    get childNodes() { return this.children; }
    append(...nodes) {
        const empty = !this.children.length;
        this.children.push(...nodes);
        if (this.tag === 'select' && empty && nodes.length) this.value = nodes[0].value;
    }
    replaceChildren(...nodes) { this.children = []; if (this.tag === 'select') this.value = ''; this.append(...nodes); }
    setAttribute() {}
    addEventListener(event, handler) { this.listeners[event] = handler; }
}

async function main() {
    const elements = Object.fromEntries(['bundle','repository','language','priority','sort','files','details','status']
        .map(id => [id, new Element(['bundle','repository','language','priority','sort'].includes(id) ? 'select' : 'div')]));
    elements.sort.value = 'path';
    function row(id, repo, language) {
        return {path: `${id}.java`, file_id: id, repository_id: repo, revision: id.repeat(40), language,
            sonar: {maintainability_debt_minutes: {status:'MISSING', value:null}, metrics:{}, source:{}, issues:[]},
            git: {status:'MISSING'}, ai: {status:'NOT_RUN'}, priority:{level:'Low', reason:'fixture'}, evidence:{cutoff_utc:'fixture'}};
    }
    const files = {a:[row('a','old-repo','Java')], b:[row('b','new-repo','Python')]};
    const requests = [];
    let pendingOld;
    const context = vm.createContext({URLSearchParams,
        document: {getElementById: id => elements[id], createElement: tag => new Element(tag)},
        fetch: async url => {
            requests.push(url);
            if (url.endsWith('/bundles')) return {ok:true, json:async () => ['a','b'].map(bundle_id => ({bundle_id, heuristic:'v1'}))};
            const identity = url.match(/\/bundles\/(\w+)\/files/)[1];
            if (pendingOld && identity === 'a') return pendingOld;
            return {ok:true, json:async () => files[identity]};
        }});
    vm.runInContext(fs.readFileSync(path.join(__dirname, '../../app/file_risk/static/file-risk.js'), 'utf8'), context);
    // Drain the asynchronous automatic start, then inspect actual rendered state.
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(elements.repository.children.map(n => n.value), ['', 'old-repo']);
    vm.runInContext('show(current[0])', context);
    assert.match(elements.details.children[0].textContent, /a.java/);
    elements.repository.value = 'old-repo';
    elements.language.value = 'Java';
    await elements.language.listeners.change();
    assert.equal(elements.repository.value, 'old-repo');
    assert.equal(vm.runInContext('selected.revision', context), 'a'.repeat(40));
    assert.match(requests.at(-1), /repository=old-repo&language=Java/);

    // An older response must not replace the new bundle's rendered rows.
    let resolveOld;
    pendingOld = new Promise(resolve => { resolveOld = resolve; });
    const oldRefresh = vm.runInContext('refresh()', context);
    elements.bundle.value = 'b';
    const switching = elements.bundle.listeners.change();
    assert.equal(vm.runInContext('selected', context), null);
    assert.equal(elements.details.children[0].textContent, 'File details');
    assert.equal(elements.repository.value, '');
    assert.equal(elements.language.value, '');
    await switching;
    assert.deepEqual(elements.repository.children.map(n => n.value), ['', 'new-repo']);
    assert.deepEqual(elements.language.children.map(n => n.value), ['', 'Python']);
    assert.doesNotMatch(requests.at(-1), /old-repo|Java/);
    resolveOld({ok:true, json:async () => files.a});
    await oldRefresh;
    assert.equal(vm.runInContext('current[0].revision', context), 'b'.repeat(40));
    assert.equal(vm.runInContext('selected', context), null);
    elements.language.value = 'Python';
    await elements.language.listeners.change();
    assert.equal(elements.language.value, 'Python');
    assert.match(requests.at(-1), /language=Python/);
    console.log('Dashboard bundle-switch, filter retention and stale-response checks passed');
}
main().catch(error => { console.error(error); process.exitCode = 1; });
